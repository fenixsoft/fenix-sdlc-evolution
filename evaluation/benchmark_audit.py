#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""benchmark_audit.py — 基准腐化审计器（SPEC add-benchmark-audit-cadence）。

季度一条命令出评测集健康报告（协议 docs/help/guides/ablation-protocol.md §9；
设计稿 §13.2 行 19）。SWE-bench Pro V2 的教训是静态基准会腐化（731 任务中
480 需修复/退役，腐化率 66%），本工具对评测卡池做四类机械检查并按退役/修复
比例给阈值告警（协议健康线：退役/修复比例 < 10%）。

四类检查（逐卡）：

  1. 镜像可构建 ``image_buildable``：卡六件齐全（load_card 结构校验）+
     reference.tar 安全解包 + hidden_tests.py / nfr_tests.py 语法可编译。
     卡的「镜像」即参考工作区装配体，装配失败 = 镜像不可构建。
  2. 隐藏测试绿 ``hidden_tests_green``：在参考工作区采 NFR 基线（经
     L2B_NFR_BASELINE 握手）后跑 hidden_tests.py，SUMMARY failed=0 且退出
     码 0——与 l2b_validate 作者侧门槛同语义，检「隐藏测试在参考实现上
     仍全绿」的漂移。
  3. 尺子有效 ``ruler_valid``：``# covers:`` 注解覆盖 card.yaml req_ids 全集
     + NFR 阈值键在场 + reference_spec.md（金标）非空——尺子（隐藏测试 +
     阈值 + 金标）缺件即尺子失效。
  4. 可解性复验 ``solvability``：按比例抽样（design D1，--sample-ratio 缺省
     0.1，sha256 种子排名确定性口径）经 --solve-cmd 派独立 agent 从 spec.md
     文本解题，隐藏测试在派发之后盲注入其工作区复跑（与路 B 盲解同纪律：
     agent 工作期间不可见）；未提供 --solve-cmd / 比例 ≤0 / 无合格卡时整段
     skipped（如实留痕，不计分母）。

动作词表（ingest.py ``--retire`` 退役阶段按同词表消费，actions =
[retire, repair, unsolvable]）：

  ok         适用检查全过
  repair     可修复损坏（结构缺件 / 元数据不一致 / 测试语法错 / 隐藏测试在
             参考上失败 / NFR 基线采集失败 / 尺子无效）
  retire     镜像级损坏（reference.tar 解包失败或含不安全成员）
  unsolvable 可解性复验失败（独立 agent 从文本解题未过隐藏测试）

阈值（design D2）：退役/修复比例 = (repair + retire + unsolvable) / 总卡数
> 0.10 → ``needs_attention: true``；恰好 10% 不告警（严格大于）。

报告落盘 ``--out-dir``（缺省 evaluation/reports/benchmark_audit/，相对路径
以仓库根锚定）：health.json（schema benchmark-audit/1，字段面见
evaluation/reports/benchmark_audit_schema.json；该路径同时是
ingest_config.yaml retire.audit_report 的缺省消费路径）与 report.md（按
evaluation/reports/benchmark_audit_template.md 模板填充）。

退出码（evaluation 既有口径）：0 健康（无退役/修复/不可解条目）/ 3 判定
不过（存在退役或修复或不可解条目，有效信号非基架失败）/ 1 基架错误（池
目录缺失、无卡、solve-cmd 模板占位符非法等）。

零第三方依赖。卡结构与解析语义单源复用 ``l2b_validate``（受限 YAML 解析、
安全解包、覆盖注解正则、NFR 基线握手、结构校验），保证审计口径与作者侧
验证门槛零漂移——审计与出题门用同一把尺。
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import re
import shutil
import sys
import tarfile
import tempfile
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]

# 卡结构与解析语义单源复用 l2b_validate（作者侧验证门槛）：
# load_card（结构校验）/ safe_extract_tar（防御性解包）/ coverage_of（REQ
# 覆盖对账）/ parse 侧 NFR 基线握手——审计与出题门必须用同一把尺。
sys.path.insert(0, str(Path(__file__).resolve().parent))
from l2b_validate import (  # noqa: E402 — 同目录评测工具单源复用
    NFR_BASELINE_ENV,
    ScaffoldError,
    _run,
    coverage_of,
    load_card,
    safe_extract_tar,
)

DEFAULT_POOL = "data/l2b/cards"
DEFAULT_OUT_DIR = "evaluation/reports/benchmark_audit"
DEFAULT_TEMPLATE = REPO_ROOT / "evaluation" / "reports" / "benchmark_audit_template.md"

REPORT_SCHEMA = "benchmark-audit/1"
NEEDS_ATTENTION_RATIO = 0.10  # design D2：退役/修复比例 > 10% 触发告警
DEFAULT_SAMPLE_RATIO = 0.10   # design D1：可解性抽样比例缺省 10%
DEFAULT_AUDIT_SEED = "benchmark-audit"

SUMMARY_RE = re.compile(r"SUMMARY\s+passed=(\d+)\s+failed=(\d+)")

CHECK_KEYS = ("image_buildable", "hidden_tests_green", "ruler_valid", "solvability")
_GLYPH = {"pass": "✓", "fail": "✗", "skipped": "—"}


def current_quarter(now: datetime | None = None) -> str:
    """按 UTC 推导季度标签（如 2026-Q4）。"""
    dt = now or datetime.now(timezone.utc)
    return f"{dt.year}-Q{(dt.month - 1) // 3 + 1}"


# ---------------------------------------------------------------------------
# 确定性抽样（design D1）
# ---------------------------------------------------------------------------


def sample_ids(ids: list, ratio: float, seed: str) -> list:
    """确定性抽样：sha256("<seed>|<id>") 十六进制排名取前 n。

    与月度回放（§4.4）与金丝雀（§4.6）同款种子排名口径：同种子 + 同池
    必抽到同一组卡，可重复、可审计。
    """
    if ratio <= 0 or not ids:
        return []
    n = min(len(ids), max(1, int(round(len(ids) * ratio))))
    ranked = sorted(
        ids, key=lambda cid: hashlib.sha256(f"{seed}|{cid}".encode("utf-8")).hexdigest()
    )
    return ranked[:n]


# ---------------------------------------------------------------------------
# 单卡四类检查
# ---------------------------------------------------------------------------


def audit_card(card: dict, work_root: Path, opts) -> dict:
    """单卡四类检查（solvability 留给抽样阶段填写），返回结果 dict。

    检查失败不抛异常，全部结论落字段；``_baseline`` 供可解性复验复用
    （盲解产物跑隐藏测试需要同一份 NFR 基线握手）。
    """
    cid = card["id"]
    meta = card["yaml"]
    result = {
        "id": cid,
        "family": meta.get("family"),
        "tier": meta.get("tier"),
        "title": meta.get("title"),
        "action": "ok",
        "reasons": [],
        "checks": {
            "image_buildable": {"status": None, "reason": ""},
            "hidden_tests_green": {"status": None, "passed": None, "total": None, "reason": ""},
            "ruler_valid": {"status": None, "uncovered": [], "reason": ""},
            "solvability": {"status": None, "reason": ""},
        },
    }
    checks = result["checks"]
    reasons = result["reasons"]
    timeout = opts.per_card_timeout

    # ── 检查 3：尺子有效（只读卡面，独立于参考工作区）──
    req_ids = [str(r) for r in (meta.get("req_ids") or [])]
    ruler_problems: list = []
    uncovered: list = []
    hidden_path = card["dir"] / "hidden_tests.py"
    if hidden_path.is_file():
        covered = coverage_of(hidden_path.read_text(encoding="utf-8"))
        uncovered = [r for r in req_ids if r not in covered]
        if uncovered:
            ruler_problems.append(f"REQ 覆盖缺口: {uncovered}")
    else:
        ruler_problems.append("hidden_tests.py 缺失，覆盖对账不可行")
    nfr = meta.get("nfr")
    if not isinstance(nfr, dict) or not nfr:
        ruler_problems.append("card.yaml NFR 阈值缺失")
    refspec = card["dir"] / "reference_spec.md"
    if not refspec.is_file() or not refspec.read_text(encoding="utf-8").strip():
        ruler_problems.append("reference_spec.md（金标）空缺")
    checks["ruler_valid"] = {
        "status": "fail" if ruler_problems else "pass",
        "uncovered": uncovered,
        "reason": "; ".join(ruler_problems),
    }
    reasons.extend(ruler_problems)

    # ── 检查 1：镜像可构建（结构 + 解包 + 测试文件可编译）──
    image_reasons: list = []
    unpack_failed = False
    structure_problems = list(card["problems"])  # load_card 结构/元数据校验
    if structure_problems:
        image_reasons.append("结构缺件/元数据问题: " + "; ".join(structure_problems))
    else:
        ws = work_root / ("ref_" + cid)
        ws.mkdir(parents=True, exist_ok=True)
        try:
            safe_extract_tar(card["dir"] / "reference.tar", ws)
            for name in ("hidden_tests.py", "nfr_tests.py"):
                shutil.copy2(card["dir"] / name, ws / name)
        except (ScaffoldError, tarfile.TarError, OSError) as e:
            unpack_failed = True
            image_reasons.append(f"reference.tar 解包失败: {e}")
        if not unpack_failed:
            for name in ("hidden_tests.py", "nfr_tests.py"):
                try:
                    ast.parse((card["dir"] / name).read_text(encoding="utf-8"), filename=name)
                except (SyntaxError, ValueError) as e:
                    image_reasons.append(f"{name} 语法错误: {e}")
    checks["image_buildable"] = {
        "status": "fail" if image_reasons else "pass",
        "reason": "; ".join(image_reasons),
    }
    reasons.extend(image_reasons)

    # ── 检查 2：隐藏测试绿（需可用的参考工作区）──
    if image_reasons:
        checks["hidden_tests_green"] = {
            "status": "skipped", "passed": None, "total": None,
            "reason": "镜像不可构建，隐藏测试无法执行",
        }
    else:
        ws = work_root / ("ref_" + cid)
        rc, out, err = _run([sys.executable, "nfr_tests.py", "--emit-baseline"], ws, timeout)
        baseline = None
        if rc == 0:
            try:
                baseline = json.loads(out.strip().splitlines()[-1])
            except (ValueError, IndexError):
                baseline = None
        if baseline is None:
            checks["hidden_tests_green"] = {
                "status": "fail", "passed": None, "total": None,
                "reason": f"NFR 参考基线采集失败 rc={rc}: {(err or out).strip()[:300]}",
            }
            reasons.append(checks["hidden_tests_green"]["reason"])
        else:
            result["_baseline"] = baseline
            env = {NFR_BASELINE_ENV: json.dumps(baseline, ensure_ascii=False)}
            rc, out, err = _run([sys.executable, "hidden_tests.py"], ws, timeout, env)
            m = SUMMARY_RE.search(out)
            if m:
                passed, failed = int(m.group(1)), int(m.group(2))
                green = rc == 0 and failed == 0
                fail_lines = [ln.strip() for ln in out.splitlines() if ln.startswith("FAIL")]
                checks["hidden_tests_green"] = {
                    "status": "pass" if green else "fail",
                    "passed": passed, "total": passed + failed,
                    "reason": "" if green else
                    f"隐藏测试未全绿（failed={failed}: {'; '.join(fail_lines[:4])}）",
                }
            else:
                checks["hidden_tests_green"] = {
                    "status": "fail", "passed": None, "total": None,
                    "reason": f"hidden_tests.py 无 SUMMARY 行 rc={rc}: {(err or out).strip()[-300:]}",
                }
            if checks["hidden_tests_green"]["status"] == "fail":
                reasons.append(checks["hidden_tests_green"]["reason"])

    # ── 动作判定（solvability 由抽样阶段覆写）──
    if unpack_failed:
        result["action"] = "retire"
    elif any(c["status"] == "fail" for k, c in checks.items() if k != "solvability"):
        result["action"] = "repair"
    return result


def solve_check(card: dict, baseline, work_root: Path, opts) -> dict:
    """可解性复验：独立 agent 从 spec.md 文本解题，隐藏测试盲注入复跑。"""
    cid = card["id"]
    ws = work_root / ("solve_" + cid)
    ws.mkdir(parents=True, exist_ok=True)
    shutil.copy2(card["dir"] / "spec.md", ws / "spec.md")
    if (card["dir"] / "seed").is_dir():  # migration / cross 族遗留输入资产
        shutil.copytree(card["dir"] / "seed", ws / "seed")
    try:
        cmd = opts.solve_cmd.format(
            repo_root=str(REPO_ROOT),
            card_dir=str(card["dir"].resolve()),
            workspace=str(ws),
            spec=str((card["dir"] / "spec.md").resolve()),
        )
    except (KeyError, IndexError, ValueError) as e:
        return {"status": "fail", "reason": f"solve-cmd 模板占位符非法: {e}"}
    rc, out, err = _run(cmd.split(), ws, opts.solve_timeout)
    if rc != 0:
        return {"status": "fail", "reason": f"agent 派发失败 rc={rc}: {(err or out).strip()[-300:]}"}
    # 隐藏测试在派发之后盲注入（与路 B 盲解同纪律：agent 工作期间不可见）
    shutil.copy2(card["dir"] / "hidden_tests.py", ws / "hidden_tests.py")
    env = None
    if baseline:
        env = {NFR_BASELINE_ENV: json.dumps(baseline, ensure_ascii=False)}
    rc, out, err = _run([sys.executable, "hidden_tests.py"], ws, opts.per_card_timeout, env)
    m = SUMMARY_RE.search(out)
    if m and rc == 0 and int(m.group(2)) == 0:
        return {"status": "pass", "reason": ""}
    if m:
        return {"status": "fail", "reason": f"盲解产物隐藏测试未全绿（failed={m.group(2)}）"}
    return {"status": "fail", "reason": f"盲解产物无 SUMMARY 行 rc={rc}: {(err or out).strip()[-300:]}"}


# ---------------------------------------------------------------------------
# 报告渲染（benchmark_audit_template.md 占位符填充）
# ---------------------------------------------------------------------------


def _fill_template(template_text: str, ctx: dict) -> str:
    """占位符填充；残留 {{...}} 视为模板漂移，显式失败（不落半填充报告）。"""
    out = template_text
    for k, v in ctx.items():
        out = out.replace("{{" + k + "}}", str(v))
    leftovers = sorted(set(re.findall(r"\{\{([a-z_]+)\}\}", out)))
    if leftovers:
        raise ScaffoldError(f"模板占位符未填充（模板与实现漂移）: {leftovers}")
    return out


def render_report(report: dict) -> str:
    """按模板渲染 Markdown 报告（占位符面与 benchmark_audit_template.md 对齐）。"""
    s = report["summary"]
    sv = s["solvability"]
    findings = [r for r in report["tasks"] if r["action"] != "ok"]
    if findings:
        finding_rows = "\n".join(
            f"| {r['id']} | {r['action']} | {'; '.join(r['reasons'])} |" for r in findings
        )
    else:
        finding_rows = "（无——本轮无退役/修复/不可解条目）"

    task_rows = "\n".join(
        f"| {r['id']} | {r['action']} "
        f"| {_GLYPH[r['checks']['image_buildable']['status']]} "
        f"| {_GLYPH[r['checks']['hidden_tests_green']['status']]} "
        f"| {_GLYPH[r['checks']['ruler_valid']['status']]} "
        f"| {_GLYPH[r['checks']['solvability']['status']]} "
        f"| {'; '.join(r['reasons'])[:100]} |"
        for r in report["tasks"]
    )

    if sv["mode"] == "dispatched":
        lines = [
            f"样本 {len(sv['sampled'])} 卡（合格池 {sv['eligible']} 卡 × 比例 "
            f"{sv['sample_ratio']:.0%}，确定性口径 sha256(\"{sv['seed']}|<卡id>\") 十六进制排名）：",
            "",
            "| 卡 | 结果 | 原因 |",
            "|---|---|---|",
        ]
        for r in report["tasks"]:
            sc = r["checks"]["solvability"]
            if sc["status"] == "skipped":
                continue
            lines.append(f"| {r['id']} | {_GLYPH[sc['status']]} | {sc['reason']} |")
        solvability_section = "\n".join(lines)
    else:
        solvability_section = (
            f"> 状态：未执行——{sv['skip_reason'] or '未配置可解性复验'}（不计分母，如实留痕）"
        )

    ctx = {
        "quarter": report["quarter"],
        "generated_at": report["generated_at"],
        "pool": report["pool"],
        "pool_cards": s["total"],
        "audit_seed": report["audit_seed"],
        "sample_ratio_pct": f"{sv['sample_ratio']:.0%}",
        "threshold_pct": f"{s['threshold']:.0%}",
        "action_ratio_pct": f"{s['action_ratio']:.1%}",
        "needs_attention_text": (
            f"是（退役/修复比例 {s['action_ratio']:.1%} > 阈值 {s['threshold']:.0%}）"
            if s["needs_attention"]
            else f"否（退役/修复比例 {s['action_ratio']:.1%} ≤ 阈值 {s['threshold']:.0%}）"
        ),
        "ok_n": s["ok"],
        "repair_n": s["repair"],
        "retire_n": s["retire"],
        "unsolvable_n": s["unsolvable"],
        "findings_table_rows": finding_rows,
        "solvability_section": solvability_section,
        "tasks_table_rows": task_rows,
    }
    return _fill_template(DEFAULT_TEMPLATE.read_text(encoding="utf-8"), ctx)


# ---------------------------------------------------------------------------
# 池级审计
# ---------------------------------------------------------------------------


def audit_pool(opts) -> dict:
    """对卡池做四类检查 → 健康报告 dict（health.json 内容本体）。"""
    cards_root = Path(opts.cards)
    if not cards_root.is_dir():
        raise ScaffoldError(f"卡目录不存在: {cards_root}")
    dirs = sorted(p for p in cards_root.iterdir() if p.is_dir())
    if opts.card:
        dirs = [d for d in dirs if d.name in set(opts.card)]
    if opts.family:
        dirs = [d for d in dirs if load_card(d)["yaml"].get("family") in set(opts.family)]
    if not dirs:
        raise ScaffoldError(f"未发现任何卡目录（检查 --cards / --card / --family）: {cards_root}")
    cards = [load_card(d) for d in dirs]

    with tempfile.TemporaryDirectory(prefix="benchmark_audit_") as td:
        work_root = Path(td)
        baselines: dict = {}
        results = []
        for card in cards:
            res = audit_card(card, work_root, opts)
            baselines[card["id"]] = res.pop("_baseline", None)
            results.append(res)

        # ── 检查 4：可解性复验（design D1 抽样；只在静态检查全过的卡中抽）──
        eligible = [r["id"] for r in results if r["action"] == "ok"]
        by_id = {r["id"]: r for r in results}
        card_by_id = {c["id"]: c for c in cards}
        solv = {
            "mode": "skipped",
            "sample_ratio": float(opts.sample_ratio),
            "seed": opts.seed,
            "eligible": len(eligible),
            "sampled": [],
            "dispatched": 0,
            "passed": 0,
            "failed": 0,
            "skip_reason": "",
        }
        if float(opts.sample_ratio) <= 0:
            solv["skip_reason"] = f"抽样比例 {opts.sample_ratio} ≤ 0——可解性复验跳过"
        elif not opts.solve_cmd:
            solv["skip_reason"] = (
                "未提供 --solve-cmd（独立 agent 派发命令）——可解性复验整段跳过，不计分母"
            )
        elif not eligible:
            solv["skip_reason"] = "无静态检查全过的卡可抽样"
        else:
            sampled = sample_ids(eligible, float(opts.sample_ratio), opts.seed)
            solv["mode"] = "dispatched"
            solv["sampled"] = sampled
            for cid in sampled:
                out = solve_check(card_by_id[cid], baselines.get(cid), work_root, opts)
                by_id[cid]["checks"]["solvability"] = out
                solv["dispatched"] += 1
                if out["status"] == "pass":
                    solv["passed"] += 1
                elif out["status"] == "fail":
                    solv["failed"] += 1
                    by_id[cid]["action"] = "unsolvable"
                    by_id[cid]["reasons"].append(f"可解性复验失败: {out['reason']}")

        # 未派发的卡：solvability 如实标 skipped（不计分母）
        for r in results:
            c = r["checks"]["solvability"]
            if c["status"] is None:
                c["status"] = "skipped"
                c["reason"] = (
                    "静态检查未过，不入可解性抽样" if r["action"] != "ok"
                    else f"未入本轮抽样（比例 {opts.sample_ratio:.0%}，seed={opts.seed}）"
                )

    counts = {"ok": 0, "repair": 0, "retire": 0, "unsolvable": 0}
    for r in results:
        counts[r["action"]] += 1
    total = len(results)
    ratio = (
        (counts["repair"] + counts["retire"] + counts["unsolvable"]) / total if total else 0.0
    )
    report = {
        "schema": REPORT_SCHEMA,
        "kind": "benchmark_audit",
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "quarter": opts.quarter or current_quarter(),
        "pool": str(cards_root),
        "audit_seed": opts.seed,
        "summary": {
            "total": total,
            "ok": counts["ok"],
            "repair": counts["repair"],
            "retire": counts["retire"],
            "unsolvable": counts["unsolvable"],
            "action_ratio": round(ratio, 4),
            "threshold": NEEDS_ATTENTION_RATIO,
            "needs_attention": bool(ratio > NEEDS_ATTENTION_RATIO),
            "solvability": solv,
        },
        "tasks": results,
    }

    for r in results:
        line_reason = "; ".join(r["reasons"])[:120]
        print(f"{r['action'].upper():<10} {r['id']}" + (f" — {line_reason}" if line_reason else ""))

    # 落盘：health.json（ingest 退役阶段消费）+ report.md（模板填充）
    out_dir = Path(opts.out_dir)
    if not out_dir.is_absolute():
        out_dir = REPO_ROOT / out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "health.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    if DEFAULT_TEMPLATE.is_file():
        (out_dir / "report.md").write_text(render_report(report), encoding="utf-8")
        print(f"[report] 已生成 {out_dir / 'health.json'} 与 {out_dir / 'report.md'}")
    else:
        print(f"[report] 已生成 {out_dir / 'health.json'}（模板缺席，report.md 跳过）")
    return report


# ---------------------------------------------------------------------------
# --self-check：内置迷你卡全流程自检（工具自身冒烟通道）
# ---------------------------------------------------------------------------

MINI_IMPL = "def add(a, b):\n    return a + b\n"

MINI_NFR = '''"""self-check 迷你卡 NFR 测试（--emit-baseline / 默认模式两段契约）。"""
import json, os, sys, time
from mini_calc import add


def measure():
    t0 = time.perf_counter()
    for _ in range(100):
        add(1, 2)
    return (time.perf_counter() - t0) * 1000


def main():
    if "--emit-baseline" in sys.argv:
        print(json.dumps({"smell_density_per_kloc": 0.0, "security_violations": 0,
                          "workload_ms": measure()}))
        return 0
    base = json.loads(os.environ["L2B_NFR_BASELINE"])
    ok = measure() <= max(base["workload_ms"] * 5.0, base["workload_ms"] + 200.0)
    print(json.dumps({"nfr_pass": ok, "reason": "" if ok else "性能超预算"}))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
'''


def _mini_hidden(broken: bool) -> str:
    val = 4 if broken else 3  # broken：断言与参考实现行为相悖 → 隐藏测试在参考上失败
    return (
        '"""self-check 迷你卡隐藏测试。"""\n'
        "import sys\n"
        "from mini_calc import add\n"
        "CASES = []\n"
        "def check(name, req, fn):\n"
        "    try:\n"
        "        fn()\n"
        "        CASES.append((name, True))\n"
        "    except Exception:\n"
        "        CASES.append((name, False))\n"
        "def t_sum():\n"
        f"    assert add(1, 2) == {val}\n"
        "def t_zero():\n"
        "    assert add(0, 5) == 5\n"
        "def main():\n"
        '    check("和", "REQ-1", t_sum)  # covers: REQ-1\n'
        '    check("零元", "REQ-2", t_zero)  # covers: REQ-2\n'
        "    for name, ok in CASES:\n"
        '        print(("PASS" if ok else "FAIL"), name)\n'
        "    passed = sum(1 for _, ok in CASES if ok)\n"
        '    print("SUMMARY passed=%d failed=%d" % (passed, len(CASES) - passed))\n'
        "    return 1 if any(not ok for _, ok in CASES) else 0\n"
        'if __name__ == "__main__":\n'
        "    sys.exit(main())\n"
    )


def _build_mini_card(card_dir: Path, card_id: str, broken: bool) -> None:
    """编程构造六件迷你卡（结构与 data/l2b/cards 一致，不依赖实库内容）。"""
    card_dir.mkdir(parents=True)
    impl = card_dir / "_staging_impl.py"
    impl.write_text(MINI_IMPL, encoding="utf-8")
    with tarfile.open(str(card_dir / "reference.tar"), "w") as tf:
        tf.add(str(impl), arcname="mini_calc.py")
    impl.unlink()
    (card_dir / "hidden_tests.py").write_text(_mini_hidden(broken), encoding="utf-8")
    (card_dir / "nfr_tests.py").write_text(MINI_NFR, encoding="utf-8")
    (card_dir / "spec.md").write_text(
        "# self-check 迷你卡\n\n- REQ-1 add(1,2) 返回 3\n- REQ-2 add(0,5) 返回 5\n",
        encoding="utf-8",
    )
    (card_dir / "reference_spec.md").write_text(
        "# 参考规格（金标对照）\n\nadd 返回两参之和。\n", encoding="utf-8"
    )
    (card_dir / "card.yaml").write_text(
        f"id: {card_id}\n"
        "family: lib\n"
        "tier: low\n"
        "title: self-check 迷你卡\n"
        "req_ids: [REQ-1, REQ-2]\n"
        "nfr:\n"
        "  smell_density_max_ratio: 1.5\n"
        "  security_violations_max: 0\n"
        "  workload_time_ratio: 5.0\n"
        "iso5055_baseline:\n"
        "  security:\n"
        "    critical_findings: 0\n"
        "  maintainability:\n"
        "    smell_density_per_kloc: 0.0\n",
        encoding="utf-8",
    )


# 完美 agent 替身：把参考实现解进工作区（从 spec.md「解题」的确定性替身）
SELF_CHECK_SOLVER = '''"""self-check 模拟 solver：解包 reference.tar 作为解题产物。"""
import argparse
import tarfile
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("--card")
p.add_argument("--out")
a = p.parse_args()
ws = Path(a.out)
ws.mkdir(parents=True, exist_ok=True)
with tarfile.open(str(Path(a.card) / "reference.tar")) as tf:
    tf.extractall(str(ws))
print("solved")
'''


def self_check() -> int:
    """迷你卡全流程自检：健康卡全过 + 损坏卡 repair + 抽样派发 + 报告落盘。"""
    with tempfile.TemporaryDirectory(prefix="benchmark_audit_selfcheck_") as td:
        root = Path(td)
        cards_root = root / "cards"
        _build_mini_card(cards_root / "selfcheck-ok-01", "selfcheck-ok-01", broken=False)
        _build_mini_card(cards_root / "selfcheck-broken-01", "selfcheck-broken-01", broken=True)
        solver = root / "fake_solver.py"
        solver.write_text(SELF_CHECK_SOLVER, encoding="utf-8")

        class _Opts:
            cards = str(cards_root)
            card = []
            family = []
            sample_ratio = 1.0
            seed = "selfcheck"
            solve_cmd = f"python3 {solver} --card {{card_dir}} --out {{workspace}}"
            solve_timeout = 120
            per_card_timeout = 60
            quarter = "self-check"
            out_dir = str(root / "out")

        try:
            report = audit_pool(_Opts())
        except ScaffoldError as e:
            print(f"self-check: FAIL（{e}）")
            return 1
        s = report["summary"]
        by_id = {r["id"]: r for r in report["tasks"]}
        ok_card = by_id["selfcheck-ok-01"]
        broken_card = by_id["selfcheck-broken-01"]
        problems = []
        if (s["total"], s["ok"], s["repair"], s["unsolvable"]) != (2, 1, 1, 0):
            problems.append(f"计数不符: {s}")
        if broken_card["action"] != "repair":
            problems.append(f"损坏卡动作应为 repair: {broken_card['action']}")
        if ok_card["action"] != "ok" or ok_card["checks"]["solvability"]["status"] != "pass":
            problems.append(f"健康卡应为 ok + 可解性 pass: {ok_card}")
        if s["needs_attention"] is not True:  # 1/2 = 50% > 10%
            problems.append("needs_attention 应为 true")
        if not (Path(_Opts.out_dir) / "health.json").is_file():
            problems.append("health.json 未落盘")
        if problems:
            print("self-check: FAIL")
            for p in problems:
                print(f"  - {p}")
            return 1
    print("self-check: PASS（迷你卡结构/镜像/隐藏/尺子/抽样派生/报告落盘全流程通过）")
    return 0


# ---------------------------------------------------------------------------
# 入口
# ---------------------------------------------------------------------------


def parse_args(argv: list) -> argparse.Namespace:
    ap = argparse.ArgumentParser(
        description="基准腐化审计器（可解性复验 / 隐藏测试绿 / 镜像可构建 / 尺子有效 → 健康报告）",
    )
    ap.add_argument("--cards", default=DEFAULT_POOL, help="任务卡目录根（默认 data/l2b/cards）")
    ap.add_argument("--card", action="append", default=[], help="只审计指定卡 id（可重复）")
    ap.add_argument("--family", action="append", default=[], help="只审计指定族（可重复）")
    ap.add_argument("--sample-ratio", type=float, default=DEFAULT_SAMPLE_RATIO,
                    help="可解性复验抽样比例（design D1，缺省 0.1）")
    ap.add_argument("--seed", default=DEFAULT_AUDIT_SEED,
                    help="抽样种子（sha256(\"<seed>|<卡id>\") 排名口径，缺省 benchmark-audit）")
    ap.add_argument("--solve-cmd", default=None,
                    help="可解性复验的独立 agent 派发命令模板（占位符 "
                         "{card_dir} {workspace} {spec} {repo_root}；缺省不派发、整段 skipped）")
    ap.add_argument("--solve-timeout", type=int, default=900,
                    help="每次可解性派发超时秒数（默认 900）")
    ap.add_argument("--per-card-timeout", type=int, default=120,
                    help="每段子进程超时秒数（默认 120）")
    ap.add_argument("--quarter", default=None,
                    help="审计季度标签（缺省按当前 UTC 推导，如 2026-Q4）")
    ap.add_argument("--out-dir", default=DEFAULT_OUT_DIR,
                    help="报告落盘目录（相对路径以仓库根锚定；缺省 evaluation/reports/benchmark_audit）")
    ap.add_argument("--self-check", action="store_true",
                    help="内置迷你卡全流程自检（不依赖 data/l2b）")
    return ap.parse_args(argv)


def main(argv: list | None = None) -> int:
    opts = parse_args(sys.argv[1:] if argv is None else argv)
    if opts.self_check:
        return self_check()
    try:
        report = audit_pool(opts)
    except ScaffoldError as e:
        print(f"[scaffold] {e}", file=sys.stderr)
        return 1
    s = report["summary"]
    unhealthy = (s["repair"] + s["retire"] + s["unsolvable"]) > 0
    return 3 if unhealthy else 0


if __name__ == "__main__":
    sys.exit(main())
