#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""配对 bootstrap 置信区间与预算对齐比较工具。

SPEC: build-ablation-eval-harness（T4.2）。

预注册判定规则（experiment 预注册，照抄 design.md §统计与判定，实验前冻结）：
  主指标（Path 2 = 冻结场景保持率；Path 1 = F2P 通过率）臂间均值差 ≥ 2 分
  且配对 bootstrap 95% CI 不跨零 → 该机制判定「机制显著」（可归因于被消融
  机制）；否则该机制降级为 fast-track 证据（框架裁剪候选），不追问 p 值。

  量纲折算（冻结语义不变，仅按输入量纲可执行化）：「2 分」= 2 个百分点；
  两臂输入全部取值 ∈ [0,1]（比率/0-1 二值型）时阈值折算为 0.02，否则
  （百分制）维持 2。与 docs/help/guides/ablation-protocol.md「主指标差 ≥2」
  口径一致（百分点语义）。

方法：
  - 配对 bootstrap：按任务格配对（a[i] 与 b[i] 为同一任务在两臂的主指标分），
    B=10000 次有放回重采样任务格索引，每次重算均值差 mean(a)-mean(b)，
    取 2.5%/97.5% 分位为 95% CI；固定种子 42（random.Random(42)），
    同一输入重复运行结果逐位一致。
  - 预算对齐比较见 aggregate_metrics.py（budget_aligned_comparison 字段，
    双口径并陈），本模块承担统计推断端。

  非劣性判定（协议 v2.1 §5.2，重构类改动 / agent prompt 实验）：
      配对差值（候选 − baseline）95% CI 下界 > −N 个点（初始 N=5）→ 非劣；
      与消融的「差 ≥2 且 CI 不跨零」并陈，不互相替代。
      python3 evaluation/bootstrap_ci.py --runs evaluation/runs --arm-a agents_v2a --arm-b baseline \
          --metric retention --non-inferiority 5
      （--metric：verdict 二值 0/1 · retention 场景级保持率 · rounds · tokens_out；
       同格多次有效运行取均值；只在两臂都有可判定值的格上配对）

用法:
  python3 evaluation/bootstrap_ci.py --demo          # 内置自校验数据
  python3 evaluation/bootstrap_ci.py --a 3,4,5 --b 1,2,3
      # 或 --a <json文件> --b <json文件>（等长数值数组，按任务格配对）
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
from pathlib import Path

B = 10000
SEED = 42
CI_LO, CI_HI = 0.025, 0.975
SIGNIFICANCE_THRESHOLD = 2  # 预注册：主指标差 ≥2 分（百分点）
RATIO_SCALE_THRESHOLD = SIGNIFICANCE_THRESHOLD / 100  # 比率/0-1 二值量纲折算：0.02


def _threshold_for(a: list, b: list) -> float:
    """按输入量纲折算预注册阈值（冻结语义不变：≥2 分 = 2 个百分点）。

    两臂输入全部取值 ∈ [0,1]（比率/0-1 二值型）→ 0.02；否则（百分制）→ 2。
    """
    if all(0 <= x <= 1 for x in a) and all(0 <= x <= 1 for x in b):
        return RATIO_SCALE_THRESHOLD
    return SIGNIFICANCE_THRESHOLD


def paired_bootstrap_ci(a: list, b: list, b_iters: int = B, seed: int = SEED) -> dict:
    """两臂均值差的配对 bootstrap 95% CI（固定种子，逐位可复现）。"""
    if len(a) != len(b):
        raise ValueError(f"配对数组长度不等: {len(a)} vs {len(b)}")
    if len(a) < 2:
        raise ValueError("配对格数须 ≥2")
    rng = random.Random(seed)
    diffs = []
    n = len(a)
    for _ in range(b_iters):
        idx = [rng.randrange(n) for _ in range(n)]
        diffs.append(sum(a[i] - b[i] for i in idx) / n)
    diffs.sort()
    lo = diffs[int(CI_LO * b_iters)]
    hi = diffs[min(int(CI_HI * b_iters), b_iters - 1)]
    point = statistics.mean(a) - statistics.mean(b)
    threshold = _threshold_for(a, b)
    significant = (abs(point) >= threshold) and (lo > 0 or hi < 0)
    return {
        "n_pairs": n,
        "point_estimate": round(point, 4),
        "ci95": [round(lo, 4), round(hi, 4)],
        "b": b_iters,
        "seed": seed,
        "meets_threshold": abs(point) >= threshold,
        "ci_excludes_zero": lo > 0 or hi < 0,
        "verdict": "机制显著" if significant else "降级为 fast-track 证据",
    }


def non_inferiority(a: list, b: list, margin_points: float, b_iters: int = B, seed: int = SEED) -> dict:
    """非劣性判定：候选臂 a − baseline 臂 b 的配对均值差，95% CI 下界 > −margin 即非劣。

    margin 按输入量纲折算（[0,1] 量纲取 margin_points/100，与消融阈值折算同口径）。
    """
    res = paired_bootstrap_ci(a, b, b_iters=b_iters, seed=seed)
    margin = margin_points / 100 if _threshold_for(a, b) == RATIO_SCALE_THRESHOLD else margin_points
    lo, hi = res["ci95"]
    res.update({
        "ni_margin_points": margin_points, "ni_margin": margin,
        "ni_lower_bound_ok": lo > -margin,
        "ni_verdict": "非劣（CI 下界 > −N）" if lo > -margin else "不能判定非劣（CI 下界 ≤ −N）",
    })
    return res


def paired_vectors(runs_dir, arm_a: str, arm_b: str, metric: str = "verdict") -> dict:
    """从 runs 目录构造两臂按任务格配对的向量（非 rerun、非 infra、verdict 可判定）。

    metric: verdict（pass=1/fail=0）· retention（场景级保持率）· rounds · tokens_out · tokens_in · wallclock。
    同格多次有效运行取均值；只在两臂都有可判定值的格上配对（返回 specs 对齐清单）。
    """
    try:
        from aggregate_metrics import is_infra, load_runs, retention_fraction, token_total
    except ImportError:
        from evaluation.aggregate_metrics import is_infra, load_runs, retention_fraction, token_total
    records = load_runs(Path(runs_dir))
    def value(r):
        if r.get("rerun") or is_infra(r) or r.get("verdict") not in ("pass", "fail"):
            return None
        if metric == "verdict":
            return 1.0 if r["verdict"] == "pass" else 0.0
        if metric == "retention":
            return retention_fraction(r)
        if metric == "rounds":
            return r.get("rounds")
        if metric == "wallclock":
            return r.get("wallclock")
        if metric == "tokens_out":
            return (r.get("tokens") or {}).get("out")
        if metric == "tokens_in":
            return (r.get("tokens") or {}).get("in")
        if metric == "tokens":
            return token_total(r)
        raise ValueError(f"未知 metric: {metric}")
    per: dict = {}
    for r in records:
        arm = r.get("arm") or "swe-baseline"
        if arm not in (arm_a, arm_b):
            continue
        v = value(r)
        if v is None:
            continue
        per.setdefault((r.get("spec") or r.get("instance_id"), arm), []).append(float(v))
    specs = sorted({sp for (sp, arm) in per if arm == arm_a} & {sp for (sp, arm) in per if arm == arm_b})
    a = [statistics.mean(per[(sp, arm_a)]) for sp in specs]
    b = [statistics.mean(per[(sp, arm_b)]) for sp in specs]
    return {"arm_a": arm_a, "arm_b": arm_b, "metric": metric, "specs": specs, "a": a, "b": b,
            "n_pairs": len(specs),
            "repeats_a": {sp: len(per[(sp, arm_a)]) for sp in specs},
            "repeats_b": {sp: len(per[(sp, arm_b)]) for sp in specs}}


def _parse_input(spec: str) -> list:
    p = spec.strip()
    if p.startswith("[") or p.endswith(".json"):
        raw = Path(p).read_text(encoding="utf-8") if p.endswith(".json") else p
        data = json.loads(raw)
        return [float(x) for x in data]
    return [float(x) for x in p.split(",") if x.strip()]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="配对 bootstrap CI（B=10000，种子 42；预注册判定规则见文件头）"
    )
    ap.add_argument("--a", help="臂 A 分数（逗号分隔或 JSON 文件）")
    ap.add_argument("--b", help="臂 B 分数（配对对齐）")
    ap.add_argument("--demo", action="store_true", help="内置自校验数据")
    ap.add_argument("--runs", help="runs 目录：按 --arm-a/--arm-b 构造配对向量（替代 --a/--b）")
    ap.add_argument("--arm-a", help="候选臂（非劣性：a − b）")
    ap.add_argument("--arm-b", help="baseline 臂")
    ap.add_argument("--metric", default="verdict", choices=["verdict", "retention", "rounds", "tokens_out", "tokens_in", "tokens", "wallclock"])
    ap.add_argument("--non-inferiority", type=float, metavar="N", help="非劣性界 N 个点：CI 下界 > −N 判非劣")
    ap.add_argument("--out", help="结果 JSON 落盘路径")
    args = ap.parse_args(argv)

    if args.demo:
        # 自校验数据：臂 A（baseline）10 格 8 过 2 败；臂 B（消融）同格 3 过
        # —— 0/1 二值量纲，点估计 0.5（阈值折算 0.02），预期 CI 不跨零、
        # verdict=机制显著（阈值满足性自校验）
        a = [1, 1, 1, 1, 1, 1, 1, 1, 0, 0]
        b = [1, 0, 0, 1, 0, 1, 0, 0, 0, 0]
        result = paired_bootstrap_ci(a, b)
        # 一致性自校验：同输入重跑必须逐位一致（固定种子）
        again = paired_bootstrap_ci(a, b)
        assert result == again, "bootstrap 不幂等（种子失效）"
        assert result["verdict"] == "机制显著", (
            f"demo 预期机制显著（点估计 {result['point_estimate']}、"
            f"折算阈值 {RATIO_SCALE_THRESHOLD}、CI 不跨零），实际：{result['verdict']}"
        )
        print(json.dumps(result, ensure_ascii=False, indent=2))
        print(
            f"\n预注册判定：点估计 {result['point_estimate']} "
            f"（阈值 ≥{_threshold_for(a, b)}: {result['meets_threshold']}），"
            f"95% CI {result['ci95']}"
            f"（不跨零: {result['ci_excludes_zero']}）→ {result['verdict']}"
        )
        return 0

    try:
        if args.runs:
            pv = paired_vectors(args.runs, args.arm_a, args.arm_b, args.metric)
            if pv["n_pairs"] < 2:
                print(f"配对格数不足（{pv['n_pairs']}）：两臂须在 ≥2 个相同任务格上都有可判定值", file=sys.stderr)
                return 1
            a, b = pv["a"], pv["b"]
            result = paired_vectors_report(pv, args.non_inferiority)
        elif args.a and args.b:
            result = paired_bootstrap_ci(_parse_input(args.a), _parse_input(args.b))
            if args.non_inferiority is not None:
                result = non_inferiority(_parse_input(args.a), _parse_input(args.b), args.non_inferiority)
        else:
            ap.print_help()
            return 1
    except (json.JSONDecodeError, OSError, ValueError) as exc:
        print(f"错误：输入解析或校验失败 —— {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.out:
        Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


def paired_vectors_report(pv: dict, margin_points) -> dict:
    res = paired_bootstrap_ci(pv["a"], pv["b"])
    res.update({"arm_a": pv["arm_a"], "arm_b": pv["arm_b"], "metric": pv["metric"],
                "mean_a": round(statistics.mean(pv["a"]), 4), "mean_b": round(statistics.mean(pv["b"]), 4),
                "repeats_a": pv["repeats_a"], "repeats_b": pv["repeats_b"]})
    if margin_points is not None:
        lo = res["ci95"][0]
        margin = margin_points / 100 if _threshold_for(pv["a"], pv["b"]) == RATIO_SCALE_THRESHOLD else margin_points
        res.update({"ni_margin_points": margin_points, "ni_margin": margin, "ni_lower_bound_ok": lo > -margin,
                    "ni_verdict": "非劣（CI 下界 > −N）" if lo > -margin else "不能判定非劣（CI 下界 ≤ −N）"})
    return res


if __name__ == "__main__":
    sys.exit(main())
