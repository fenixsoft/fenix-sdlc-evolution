#!/usr/bin/env python3
"""lint_agent_contracts.py — agent 提示词契约 linter（agent prompt 实验的改动前门禁）。

输入：候选 agents 目录（v2 草稿 / 英文版）+ contract_inventory.py 产出的契约清单。
检查（按严重度）：
- REQUIRED（缺任一即 rc=1）：
  * placeholders：模板引用的 ``{snake_case}`` 占位符须全部保留（prompt_builder 按字面替换，
    改名 = 注入失效 = 派发 prompt 残留占位符）；
  * load-bearing literals：core/bin/tests 有引用的机器字面量（文件名、字段名、枚举值、
    标记串）——代码按它校验/解析；
  * json_keys：JSON 代码块的键（.fenix-run-result.json 等产物 schema）；
- ADVISORY（只报告）：test_locked_static 短语——tests 中 assertIn 字面量且当前存在于静态模板
  （启发式抽取；锁定动态注入段的断言单列不入检查）。真正的大门是在打了 v2 patch 的外科医生
  worktree 里跑 fenixd 测试套件（pytest tests -k "prompt or template or agent or guard"）。

双语漂移检查：``--compare <dirA> <dirB>`` 要求两目录同名文件的 REQUIRED 集合完全相同
（zh/en 版本机器契约零漂移）。

用法：
  python3 evaluation/agent_prompt/lint_agent_contracts.py --agents-dir <dir> [--contracts <dir>]
  python3 evaluation/agent_prompt/lint_agent_contracts.py --compare <zh-dir> <en-dir>
退出码：0 通过 · 1 REQUIRED 缺失/漂移 · 2 输入不可用。
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

EVAL_ROOT = Path(__file__).resolve().parent.parent
CONTRACTS_DEFAULT = EVAL_ROOT / "agent_prompt" / "contracts"


def load_contracts(contracts_dir: Path) -> dict:
    out = {}
    for p in sorted(contracts_dir.glob("*.json")):
        if p.name.startswith("_"):
            continue
        out[p.stem] = json.loads(p.read_text(encoding="utf-8"))
    return out


def required_set(contract: dict) -> dict:
    """REQUIRED 契约集合：placeholders + load-bearing literals + json_keys。"""
    return {
        "placeholders": set(contract.get("placeholders") or []),
        "literals": {l["literal"] for l in contract.get("literals") or [] if l.get("load_bearing")},
        "json_keys": set(contract.get("json_keys") or []),
    }


def lint_dir(agents_dir: Path, contracts: dict, allow_missing: set) -> dict:
    report = {"agents_dir": str(agents_dir), "agents": {}, "ok": True}
    for stem, contract in contracts.items():
        path = agents_dir / f"{stem}.md"
        entry = {"missing": {}, "advisory_missing": [], "present": False}
        report["agents"][stem] = entry
        if not path.is_file():
            entry["missing"]["__file__"] = f"{stem}.md 不在候选目录"
            report["ok"] = False
            continue
        text = path.read_text(encoding="utf-8")
        req = required_set(contract)
        for kind, values in req.items():
            miss = sorted(v for v in values if v not in text and f"{stem}:{v}" not in allow_missing)
            if miss:
                entry["missing"][kind] = miss
        advisory = [v for v in (contract.get("test_locked") or {}).get("assert_in_static", [])
                    if v not in text and f"{stem}:{v}" not in allow_missing]
        entry["advisory_missing"] = advisory
        entry["chars"] = len(text)
        entry["lines"] = text.count("\n") + 1
        entry["present"] = True
        if entry["missing"]:
            report["ok"] = False
    return report


def compare_dirs(dir_a: Path, dir_b: Path, contracts: dict) -> dict:
    """双语/双版本漂移：REQUIRED 集合（按文件）须完全相同。"""
    out = {"a": str(dir_a), "b": str(dir_b), "drift": {}, "ok": True}
    for stem, contract in contracts.items():
        pa, pb = dir_a / f"{stem}.md", dir_b / f"{stem}.md"
        if not (pa.is_file() and pb.is_file()):
            continue
        req = required_set(contract)
        ta, tb = pa.read_text(encoding="utf-8"), pb.read_text(encoding="utf-8")
        a_all = {v for vals in req.values() for v in vals if v in ta}
        b_all = {v for vals in req.values() for v in vals if v in tb}
        if a_all != b_all:
            out["drift"][stem] = {"only_in_a": sorted(a_all - b_all), "only_in_b": sorted(b_all - a_all)}
            out["ok"] = False
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="agent 提示词契约 linter")
    ap.add_argument("--agents-dir", help="候选 agents 目录")
    ap.add_argument("--contracts", default=str(CONTRACTS_DEFAULT))
    ap.add_argument("--compare", nargs=2, metavar=("DIR_A", "DIR_B"), help="双语/双版本 REQUIRED 集合漂移检查")
    ap.add_argument("--allow-missing", default="", help="逗号分隔的 <agent>:<literal> 豁免清单（须在实验计划中说明理由）")
    ap.add_argument("--json-out", help="报告 JSON 落盘路径")
    args = ap.parse_args(argv)
    contracts_dir = Path(args.contracts)
    if not contracts_dir.is_dir():
        print(f"契约清单目录不存在: {contracts_dir}（先跑 contract_inventory.py）", file=sys.stderr)
        return 2
    contracts = load_contracts(contracts_dir)
    if not contracts:
        print(f"契约清单为空: {contracts_dir}", file=sys.stderr)
        return 2
    allow = {x.strip() for x in args.allow_missing.split(",") if x.strip()}
    rc = 0
    if args.compare:
        rep = compare_dirs(Path(args.compare[0]), Path(args.compare[1]), contracts)
        for stem, d in rep["drift"].items():
            print(f"DRIFT {stem}: only_in_a={d['only_in_a'][:8]} only_in_b={d['only_in_b'][:8]}")
        print("双语/双版本 REQUIRED 集合：" + ("一致" if rep["ok"] else f"漂移 {len(rep['drift'])} 个文件"))
        if args.json_out:
            Path(args.json_out).write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
        return 0 if rep["ok"] else 1
    if not args.agents_dir:
        ap.print_help()
        return 2
    agents_dir = Path(args.agents_dir)
    if not agents_dir.is_dir():
        print(f"候选 agents 目录不存在: {agents_dir}", file=sys.stderr)
        return 2
    rep = lint_dir(agents_dir, contracts, allow)
    for stem, e in rep["agents"].items():
        if not e["present"]:
            print(f"MISSING  {stem}: {e['missing'].get('__file__')}")
            continue
        req_n = sum(len(v) for v in e["missing"].values())
        print(f"{'FAIL' if e['missing'] else 'ok  '}  {stem:24s} lines={e['lines']:4d} chars={e['chars']:6d} "
              f"required_missing={req_n} advisory_missing={len(e['advisory_missing'])}")
        for kind, miss in e["missing"].items():
            print(f"       - {kind}: {miss[:10]}{' …' if len(miss) > 10 else ''}")
        if e["advisory_missing"]:
            print(f"       · advisory(test_locked): {e['advisory_missing'][:6]}{' …' if len(e['advisory_missing']) > 6 else ''}")
    print("RESULT: " + ("PASS" if rep["ok"] else "FAIL（REQUIRED 缺失）"))
    if args.json_out:
        Path(args.json_out).write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
