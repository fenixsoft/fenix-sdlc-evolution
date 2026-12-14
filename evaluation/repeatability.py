#!/usr/bin/env python3
"""repeatability.py — 可重复性子研究（噪声底线，协议 v2.1 §5.3）。

问题：协议「每格一次运行」对预期差 6-8 分的消融够用，但「证明没有回归」需要先知道
同臂同格重复运行本身的离散度。本工具对 runs 目录内同格（spec × arm）≥2 次非 rerun、
非 infra、verdict 可判定（pass/fail）的运行做组内统计，产出：

- cell_verdict_agreement：verdict 全一致的格占比（格级噪声底线）；
- retention_within_sd：场景级保持率（1 − 回归/期望 pass）的组内标准差均值；
- retention_between_sd：格间标准差（与 within 对照得信噪比）；
- rounds_within_sd / wallclock_within_sd：同格重复间 rounds / 墙钟的组内标准差均值；
- 每格明细（各次运行的 verdict / 保持率 / rounds / 墙钟 / 终态）。

用法：python3 evaluation/repeatability.py --runs evaluation/runs --out evaluation/runs/repeatability.json
      python3 evaluation/repeatability.py --runs evaluation/runs --arm baseline --min-repeats 2
退出码：0 产出（含「无重复格」的空报告）· 2 runs 目录不可用。
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

EVAL_ROOT = Path(__file__).resolve().parent
try:
    from eval_common import _terminate_proc_group  # noqa: F401 — 与 run_replay 同源加载约定
    from aggregate_metrics import is_infra, load_runs, retention_fraction, token_total
except ImportError:
    from evaluation.aggregate_metrics import is_infra, load_runs, retention_fraction, token_total

EVALUABLE = ("pass", "fail")


def _sd(values) -> float | None:
    vals = [v for v in values if isinstance(v, (int, float))]
    if len(vals) < 2:
        return None
    return round(statistics.stdev(vals), 4)


def analyze(records, arm: str | None = None, min_repeats: int = 2) -> dict:
    cells: dict = {}
    for r in records:
        if r.get("rerun") or is_infra(r) or r.get("verdict") not in EVALUABLE:
            continue
        a = r.get("arm") or "swe-baseline"
        if arm and a != arm:
            continue
        cells.setdefault((r.get("spec") or r.get("instance_id"), a), []).append(r)
    detail, within_ret, within_rounds, within_wall, agree_n, repeated_n = [], [], [], [], 0, 0
    between_means = []
    for (spec, a), rs in sorted(cells.items()):
        if len(rs) < min_repeats:
            continue
        repeated_n += 1
        verdicts = [r["verdict"] for r in rs]
        rets = [retention_fraction(r) for r in rs]
        rets_v = [x for x in rets if x is not None]
        rounds = [r.get("rounds") for r in rs]
        walls = [r.get("wallclock") for r in rs]
        agree = len(set(verdicts)) == 1
        agree_n += agree
        sd_ret = _sd(rets_v)
        if sd_ret is not None:
            within_ret.append(sd_ret)
        sd_r = _sd(rounds)
        if sd_r is not None:
            within_rounds.append(sd_r)
        sd_w = _sd(walls)
        if sd_w is not None:
            within_wall.append(sd_w)
        if rets_v:
            between_means.append(statistics.mean(rets_v))
        detail.append({
            "spec": spec, "arm": a, "group": rs[0].get("group"), "n": len(rs),
            "verdicts": verdicts, "verdict_agree": agree,
            "retention": rets_v, "retention_sd": sd_ret,
            "rounds": rounds, "rounds_sd": sd_r, "wallclock": walls, "wallclock_sd": sd_w,
            "final_status": [r.get("daemon_final_status") for r in rs],
            "run_ids": [r.get("run_id") for r in rs],
        })
    report = {
        "arm_filter": arm, "min_repeats": min_repeats,
        "n_cells_repeated": repeated_n,
        "n_runs_in_repeated_cells": sum(d["n"] for d in detail),
        "cell_verdict_agreement": round(agree_n / repeated_n, 4) if repeated_n else None,
        "retention_within_sd": round(statistics.mean(within_ret), 4) if within_ret else None,
        "retention_between_sd": _sd(between_means),
        "rounds_within_sd": round(statistics.mean(within_rounds), 4) if within_rounds else None,
        "wallclock_within_sd": round(statistics.mean(within_wall), 1) if within_wall else None,
        "cells": detail,
        "note": ("二元 verdict n=30 配对的 95% CI 半宽约 ±15–20 点（取决于不一致对数）；"
                 "单次 n=30 无法证明比这更细的无回归——重构类实验以连续辅指标与重复运行为主（协议 §5.2/§5.3）。"),
    }
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="可重复性子研究（噪声底线）")
    ap.add_argument("--runs", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--arm", help="只分析该臂（缺省全臂）")
    ap.add_argument("--min-repeats", type=int, default=2)
    args = ap.parse_args(argv)
    records = load_runs(Path(args.runs))
    report = analyze(records, arm=args.arm, min_repeats=args.min_repeats)
    Path(args.out).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"重复格 {report['n_cells_repeated']} / 运行 {report['n_runs_in_repeated_cells']}  "
          f"verdict 一致率={report['cell_verdict_agreement']}  "
          f"保持率组内 SD={report['retention_within_sd']} (组间 {report['retention_between_sd']})  "
          f"rounds 组内 SD={report['rounds_within_sd']}  wall 组内 SD={report['wallclock_within_sd']}")
    for d in report["cells"]:
        print(f"  {d['group'] or '?'} {d['spec'][:48]:48s} verdicts={d['verdicts']} "
              f"ret={d['retention']} rounds={d['rounds']} status={d['final_status']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
