#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cross-05 NFR 黑盒测试（可维护性阈值相对参考 / 安全扫描规则 / 性能预算）。

契约（l2b_validate.py 握手，design D2 / D5）：
  python3 nfr_tests.py --emit-baseline   # 参考工作区：stdout 末行 = 参考基线 JSON
  python3 nfr_tests.py                    # 被测工作区：读环境变量 L2B_NFR_BASELINE
退出码：0 阈值全过 / 1 存在违例 / 2 契约破坏（缺基线）。
零第三方依赖（design D5）：ast 异味度量 + re 安全规则 + perf_counter 工作负载。
"""
from __future__ import annotations

import ast
import json
import os
import re
import sys
import time
from pathlib import Path

WS = Path.cwd()
EXCLUDE_NAMES = {"hidden_tests.py", "nfr_tests.py"}
EXCLUDE_DIRS = {"seed", "__pycache__"}

# 阈值（与 card.yaml nfr 段一致；候选 ≤ 参考 × ratio，且不低于绝对下限）
SMELL_DENSITY_MAX_RATIO = 1.5
SMELL_DENSITY_FLOOR_PER_KLOC = 2.0
SECURITY_VIOLATIONS_MAX = 0
WORKLOAD_TIME_MAX_RATIO = 3.0
WORKLOAD_SLACK_MS = 100.0

# ast 异味规则（card.yaml iso5055_baseline.maintainability.smell_rules 同源）
SMELL_MAX_FUNC_STATEMENTS = 30
SMELL_MAX_DEPTH = 5
SMELL_MAX_ARGS = 6


def impl_files():
    files = []
    for p in sorted(WS.rglob("*.py")):
        rel = p.relative_to(WS)
        if any(part in EXCLUDE_DIRS for part in rel.parts):
            continue
        if p.name in EXCLUDE_NAMES:
            continue
        files.append(p)
    return files


def _stmt_count(fn):
    return sum(1 for n in ast.walk(fn) if isinstance(n, ast.stmt))


def _max_depth(fn):
    best = 0

    def rec(node, d):
        nonlocal best
        for child in ast.iter_child_nodes(node):
            nd = d + (1 if isinstance(child, (ast.If, ast.For, ast.While, ast.With,
                                              ast.Try, ast.AsyncFor, ast.AsyncWith)) else 0)
            if nd > best:
                best = nd
            rec(child, nd)

    rec(fn, 0)
    return best


def smells_of(tree):
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        if _stmt_count(node) > SMELL_MAX_FUNC_STATEMENTS:
            found.append(f"func-length:{node.name}")
        if _max_depth(node) > SMELL_MAX_DEPTH:
            found.append(f"depth:{node.name}")
        a = node.args
        n_args = len(list(getattr(a, "posonlyargs", [])) + list(a.args) + list(a.kwonlyargs))
        if n_args > SMELL_MAX_ARGS:
            found.append(f"args:{node.name}")
        for child in ast.walk(node):
            if isinstance(child, ast.ExceptHandler):
                silent = len(child.body) == 1 and isinstance(child.body[0], ast.Pass)
                broad = child.type is None or (
                    isinstance(child.type, ast.Name) and child.type.id in ("Exception", "BaseException"))
                if silent and broad:
                    found.append(f"silent-except:{node.name}")
    return found


def measure_maintainability():
    loc = 0
    smells = []
    for f in impl_files():
        src = f.read_text(encoding="utf-8", errors="replace")
        loc += sum(1 for line in src.splitlines()
                   if line.strip() and not line.strip().startswith("#"))
        try:
            tree = ast.parse(src)
        except SyntaxError:
            smells.append(f"syntax-error:{f.name}")
            continue
        smells.extend(smells_of(tree))
    smells = sorted(set(smells))
    density = (len(smells) * 1000.0) / max(loc, 200)
    return {"loc": loc, "smell_count": len(smells), "smells": smells,
            "smell_density_per_kloc": round(density, 3)}


SEC_TEXT_RULES = (
    ("hardcoded-secret",
     re.compile(r"""(?i)\b(password|passwd|secret|api_key|apikey|access_token)\s*=\s*["'][^"']{4,}["']""")),
    ("sql-string-build",
     re.compile(r"""(?i)\b(?:select\s+.+\s+from|insert\s+into|update\s+\w+\s+set|delete\s+from)\b[^;\n]*(?:%s|%d|\+\s*\w|\.format\()""")),
)


def _call_name(node):
    f = node.func
    if isinstance(f, ast.Name):
        return f.id
    if isinstance(f, ast.Attribute):
        return f.attr
    return ""


def security_violations():
    viols = []
    for f in impl_files():
        src = f.read_text(encoding="utf-8", errors="replace")
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue  # 语法违例已计入可维护性维度
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = _call_name(node)
            where = f"{f.name}:{getattr(node, 'lineno', 0)}"
            if (isinstance(node.func, ast.Name) and name in ("eval", "exec", "compile")):
                viols.append(f"dynamic-exec:{name}@{where}")
            if (name == "system" and isinstance(node.func, ast.Attribute)
                    and isinstance(node.func.value, ast.Name) and node.func.value.id == "os"):
                viols.append(f"shell-exec:os.system@{where}")
            if (name == "loads" and isinstance(node.func, ast.Attribute)
                    and isinstance(node.func.value, ast.Name) and node.func.value.id == "pickle"):
                viols.append(f"pickle-loads@{where}")
            for kw in node.keywords:
                if (kw.arg == "shell" and isinstance(kw.value, ast.Constant)
                        and kw.value.value is True):
                    viols.append(f"shell-true@{where}")
        for rule, rx in SEC_TEXT_RULES:
            for m in rx.finditer(src):
                line = src[: m.start()].count("\n") + 1
                viols.append(f"{rule}@{f.name}:{line}")
    return sorted(set(viols))


from syncer.engine import Syncer

def workload():
    store = []
    state = {"seen_ids": [], "checkpoint": 0, "dead_letters": []}
    records = [{"id": i, "name": f"n{i}", "qty": i % 3} for i in range(80)]
    records.append({"name": "bad", "qty": 1})
    syncer = Syncer(records, lambda rs: len(store.extend(rs) or rs), state, batch_size=8)
    for _ in range(10):
        store = []
        state = {"seen_ids": [], "checkpoint": 0, "dead_letters": []}
        syncer = Syncer(records, lambda rs: (store.extend(rs), len(rs))[1], state,
                        batch_size=8)
        syncer.run()

def measure_workload_ms():
    best = None
    for _ in range(3):
        t0 = time.perf_counter()
        workload()
        dt = (time.perf_counter() - t0) * 1000.0
        best = dt if best is None else min(best, dt)
    return round(best, 3)


def nfr_main():
    argv = sys.argv[1:]
    if "--emit-baseline" in argv:
        baseline = {
            "smell_density_per_kloc": measure_maintainability()["smell_density_per_kloc"],
            "security_violations": len(security_violations()),
            "workload_ms": measure_workload_ms(),
        }
        print(json.dumps(baseline))
        return 0
    raw = os.environ.get("L2B_NFR_BASELINE")
    if not raw:
        print("缺少 L2B_NFR_BASELINE（须由 l2b_validate.py 注入参考基线）", file=sys.stderr)
        return 2
    base = json.loads(raw)
    cand_m = measure_maintainability()
    cand_sec = security_violations()
    cand_ms = measure_workload_ms()
    checks = [
        {
            "name": "maintainability",
            "ok": cand_m["smell_density_per_kloc"] <= max(
                base["smell_density_per_kloc"] * SMELL_DENSITY_MAX_RATIO,
                SMELL_DENSITY_FLOOR_PER_KLOC),
            "threshold": "smell_density_per_kloc <= max(ref * 1.5, 2.0)",
            "candidate": cand_m,
        },
        {
            "name": "security",
            "ok": len(cand_sec) <= SECURITY_VIOLATIONS_MAX,
            "threshold": "violations <= 0",
            "candidate": {"violations": cand_sec},
        },
        {
            "name": "performance",
            "ok": cand_ms <= max(base["workload_ms"] * WORKLOAD_TIME_MAX_RATIO,
                                 base["workload_ms"] + WORKLOAD_SLACK_MS),
            "threshold": "workload_ms <= max(ref * 3.0, ref + 100ms)",
            "candidate": {"workload_ms": cand_ms, "ref_ms": base["workload_ms"]},
        },
    ]
    failed = [c for c in checks if not c["ok"]]
    print(json.dumps({"nfr_pass": not failed, "checks": checks,
                      "reason": "; ".join(c["name"] for c in failed)}))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(nfr_main())
