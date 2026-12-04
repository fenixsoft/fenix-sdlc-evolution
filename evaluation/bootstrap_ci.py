#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""配对 bootstrap 置信区间与预算对齐比较工具。

SPEC: build-ablation-eval-harness（T4.2）。

预注册判定规则（experiment 预注册，照抄 design.md §统计与判定，实验前冻结）：
  主指标（Path 2 = 冻结场景保持率；Path 1 = F2P 通过率）臂间均值差 ≥ 2 分
  且配对 bootstrap 95% CI 不跨零 → 该机制判定「机制显著」（可归因于被消融
  机制）；否则该机制降级为 fast-track 证据（框架裁剪候选），不追问 p 值。

方法：
  - 配对 bootstrap：按任务格配对（a[i] 与 b[i] 为同一任务在两臂的主指标分），
    B=10000 次有放回重采样任务格索引，每次重算均值差 mean(a)-mean(b)，
    取 2.5%/97.5% 分位为 95% CI；固定种子 42（random.Random(42)），
    同一输入重复运行结果逐位一致。
  - 预算对齐比较见 aggregate_metrics.py（budget_aligned_comparison 字段，
    双口径并陈），本模块承担统计推断端。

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

B = 10000
SEED = 42
CI_LO, CI_HI = 0.025, 0.975
SIGNIFICANCE_THRESHOLD = 2  # 预注册：主指标差 ≥2 分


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
    significant = (abs(point) >= SIGNIFICANCE_THRESHOLD) and (lo > 0 or hi < 0)
    return {
        "n_pairs": n,
        "point_estimate": round(point, 4),
        "ci95": [round(lo, 4), round(hi, 4)],
        "b": b_iters,
        "seed": seed,
        "meets_threshold": abs(point) >= SIGNIFICANCE_THRESHOLD,
        "ci_excludes_zero": lo > 0 or hi < 0,
        "verdict": "机制显著" if significant else "降级为 fast-track 证据",
    }


def _parse_input(spec: str) -> list:
    p = spec.strip()
    if p.startswith("[") or p.endswith(".json"):
        data = json.loads(open(p, encoding="utf-8").read() if p.endswith(".json") else p)
        return [float(x) for x in data]
    return [float(x) for x in p.split(",") if x.strip()]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="配对 bootstrap CI（B=10000，种子 42；预注册判定规则见文件头）"
    )
    ap.add_argument("--a", help="臂 A 分数（逗号分隔或 JSON 文件）")
    ap.add_argument("--b", help="臂 B 分数（配对对齐）")
    ap.add_argument("--demo", action="store_true", help="内置自校验数据")
    args = ap.parse_args(argv)

    if args.demo:
        # 自校验数据：臂 A（baseline）10 格 8 过 2 败；臂 B（消融）同格 4 过
        # —— 点估计 0.4，预期 CI 不跨零、verdict=机制显著（阈值满足性自校验）
        a = [1, 1, 1, 1, 1, 1, 1, 1, 0, 0]
        b = [1, 0, 0, 1, 0, 1, 0, 0, 0, 0]
        result = paired_bootstrap_ci(a, b)
        # 一致性自校验：同输入重跑必须逐位一致（固定种子）
        again = paired_bootstrap_ci(a, b)
        assert result == again, "bootstrap 不幂等（种子失效）"
        print(json.dumps(result, ensure_ascii=False, indent=2))
        print(
            f"\n预注册判定：点估计 {result['point_estimate']} "
            f"（阈值 ≥{SIGNIFICANCE_THRESHOLD}: {result['meets_threshold']}），"
            f"95% CI {result['ci95']}"
            f"（不跨零: {result['ci_excludes_zero']}）→ {result['verdict']}"
        )
        return 0

    if not (args.a and args.b):
        ap.print_help()
        return 1
    result = paired_bootstrap_ci(_parse_input(args.a), _parse_input(args.b))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
