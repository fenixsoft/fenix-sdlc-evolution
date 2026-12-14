#!/usr/bin/env python3
"""invalidate_runs.py — 把受基架缺陷污染的运行记录移出 runs/ 顶层，并生成补跑批次计划。

用途：P1 实证——read_spec_state 把 STATE 的 ``null`` 字面量解析成字符串 "null"，使
「升级人工」停靠规则把一切在 testing 停留 >600s 的格误停靠（parked_reason=escalated
且 error 为空）。这些格的 verdict 不可信，须移出聚合集并重跑。

选择规则（--select）：
  escalated_no_error : blocked_parked 且 parked_reason=escalated 且 error ∈ {None, "null"}
  expr:<python bool over r> : 任意表达式（r 为运行记录 dict），如 "expr:r.get('timed_out')"

动作：匹配的记录连同同名前缀的 .artifacts/ 目录、.daemon.log 移到 runs/_invalidated_<reason>/
（保留 README 说明），并写补跑计划 JSON（每格 repeats=1，timeout 按 --timeout）。
用法：
  python3 evaluation/invalidate_runs.py --runs evaluation/runs --select escalated_no_error \\
      --reason parking_null_bug --rerun-plan evaluation/batches/p1_rerun_parking_bug.json --timeout 7200
  （加 --dry-run 只列出匹配）
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import time
from pathlib import Path


def matches(r: dict, select: str) -> bool:
    if select == "escalated_no_error":
        return bool(r.get("blocked_parked")) and r.get("parked_reason") == "escalated" \
            and r.get("error") in (None, "null")
    if select.startswith("expr:"):
        return bool(eval(select[len("expr:"):], {"r": r}))  # noqa: S307 — 运维工具，本地使用
    raise ValueError(f"未知 --select: {select}")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="作废受基架缺陷污染的运行记录并生成补跑计划")
    ap.add_argument("--runs", default="evaluation/runs")
    ap.add_argument("--select", required=True)
    ap.add_argument("--reason", required=True, help="作废原因（目录名 _invalidated_<reason>）")
    ap.add_argument("--rerun-plan", help="补跑批次计划输出路径")
    ap.add_argument("--timeout", type=int, default=7200)
    ap.add_argument("--arm", default="baseline")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)

    runs = Path(args.runs)
    records = sorted(p for p in runs.glob("*.json") if ".rejudge." not in p.name)
    hit = []
    for p in records:
        try:
            r = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if matches(r, args.select):
            hit.append((p, r))
    print(f"匹配 {len(hit)} / {len(records)} 条记录（select={args.select}）:")
    for p, r in hit:
        print(f"  {r.get('spec')} r? {p.name[-21:]} verdict={r.get('verdict')} status={r.get('daemon_final_status')} "
              f"wall={int((r.get('wallclock') or 0) // 60)}m")
    if args.dry_run or not hit:
        return 0
    dest = runs / f"_invalidated_{args.reason}"
    dest.mkdir(exist_ok=True)
    cells = {}
    for p, r in hit:
        stem = p.name[:-5]
        for q in (p, runs / f"{stem}.daemon.log", runs / f"{stem}.artifacts"):
            if q.exists():
                shutil.move(str(q), str(dest / q.name))
        spec, group = r.get("spec"), r.get("group")
        cells.setdefault((spec, group), 0)
        cells[(spec, group)] += 1
    (dest / "README.md").write_text(
        f"# 作废记录（{args.reason}）\n\n移出时间 {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())}；"
        f"选择规则 `{args.select}`；共 {len(hit)} 条。原因见 evaluation/invalidate_runs.py 文件头与"
        f" docs/help/guides/ablation-protocol.md。补跑计划：{args.rerun_plan}。\n", encoding="utf-8")
    if args.rerun_plan:
        plan = {"name": Path(args.rerun_plan).stem,
                "protocol": f"补跑：{args.reason}（作废 {len(hit)} 条记录后重跑，repeats=1）",
                "cells": [{"spec": s, "arm": args.arm, "group": g, "repeats": 1, "timeout": args.timeout,
                           "note": f"{args.reason} 补跑（原 {n} 条作废）"} for (s, g), n in sorted(cells.items())]}
        Path(args.rerun_plan).parent.mkdir(parents=True, exist_ok=True)
        Path(args.rerun_plan).write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"补跑计划写出: {args.rerun_plan}（{len(cells)} 格）")
    print(f"已移入 {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
