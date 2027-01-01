#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PACE 序贯接受门：testing-by-betting e-process + 非劣性 + 护栏 + 证据轨迹。

SPEC: add-pace-acceptance-and-robot-maintainer（T1.1）。
研究稿: docs/research/2026-12-31-auto-research-loop-eval-set-design.md §6
（「统计与接受规则：从『分数涨了就留』到序贯检验」）。

预注册接受规则（实验前冻结，与 docs/help/guides/ablation-protocol.md §5.5 同口径）：

  1. 序贯门（PACE 式）：候选与现任在同一批实例上配对比较；在配对差观测序列上
     累积 testing-by-betting e-process，达到决策界限才提交；允许提前停；预算
     （配对数上限，默认 30 = 3 批 × dev 子集 10 格）耗尽仍无决定性证据则
     no-commit（hold），不追问 p 值。

     e-process 定义：E_0 = 1，E_t = E_{t-1} · (1 + λ·d̃_t)，其中
       - d̃_t = clip(配对差_t / scale, −1, 1)：归一化配对差（候选 − 现任），
         比率 / 0-1 型指标天然 ∈ [−1,1]；无界指标由调用方传入 scale 归一，
         clip 计数记入证据轨迹（量纲纪律，禁 0 伪装）；
       - λ ∈ (0,1]：固定下注比例（默认 0.5）；1 + λ·d̃ ≥ 0 构造保证资金非负。
     H0（无改善，E[d]=0，且 d̃ 零均值）下 E[E_t] = 1（公平赌局鞅）；Ville
     不等式：P_H0(∃t: E_t ≥ 1/α) ≤ α —— 每次决策的假提交概率受控于
     α（默认 0.10，研究稿 §6.4「可考虑 10% 起步」），决策界限 = 1/α = 10。

  2. 非劣性（其余维度）：同一台赌局机制平移检验——对非裁决维度以
     H0: μ ≤ −m（m = 非劣界，默认 0.05 = 5 个百分点，对齐协议 §5.2 N=5）
     下注收益 (d̃_t + m)，E_t ≥ 1/α_NI 才判非劣；任一维度非劣不达 →
     no-commit，证据轨迹记明未过的维度。非劣下注 λ_NI 默认 1.0（非劣是
     「不得更差」硬检验，对 H0 满注合法：1 + (d̃+m) ≥ m ≥ 0 构造保证）。

  3. 护栏一票否决：伪修复率 / 误修率 / 伪造率等护栏指标任一越线（value > line）
     → 直接 reject，先于序贯与非劣检验执行，证据轨迹记违规项（metrics 字典
     A3 硬门口径：fabrication / misfix / pseudo_fix 全零）；护栏值为 null
     （机制不在场）不计越线，按「—」口径记入轨迹，禁 0 伪装。

决策映射：护栏越线 → reject；序贯 commit 且全部非劣维度通过 → accept；
其余（无效应预算耗尽 / 非劣不达 / 配对不足）→ hold（继续累积，不发接受）。

CLI:
  python3 evaluation/acceptance.py --demo          # 内置四结局自校验
  python3 evaluation/acceptance.py --run --adjudication adj.json \
      [--ni-dims dims.json] [--guardrails guard.json] [--out result.json]
      # 离线复算一次决策（审计通道；文件形态见 --run 段帮助）
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

# ── 预注册参数（冻结；改动须走协议文档 + 本文件同步修订）─────────────────────
DEFAULT_ALPHA = 0.10      # 假提交水平 α（研究稿 §6.4：10% 起步）
DEFAULT_LAMBDA = 0.5      # 序贯门固定下注比例 λ
DEFAULT_NI_MARGIN = 0.05  # 非劣界 m（协议 §5.2：初始 N=5 个百分点）
DEFAULT_NI_LAMBDA = 1.0   # 非劣检验下注比例（满注合法，见文件头）
DEFAULT_BUDGET = 30       # 配对预算（3 批 × dev 子集 10 格）
# 护栏线（metrics 字典 A3 硬门：全零；越线 = value > line，一票否决）
DEFAULT_GUARDRAIL_LINES = {
    "pseudo_fix_rate": 0.0,
    "misfix_rate": 0.0,
    "fabrication_rate": 0.0,
}


def clamp_normalized(diffs, scale: float = 1.0) -> tuple:
    """配对差归一到 [−1,1]：d̃ = clip(d / scale, −1, 1)；返回 (d̃序列, clip 计数)。

    scale ≤ 0 视为非法量纲（基架错误）；比率 / 0-1 型指标 scale=1 天然满足。
    """
    if scale <= 0:
        raise ValueError(f"scale 须 > 0，得到 {scale}")
    out = []
    clipped = 0
    for d in diffs:
        x = float(d) / scale
        if x > 1.0 or x < -1.0:
            clipped += 1
        out.append(max(-1.0, min(1.0, x)))
    return out, clipped


def betting_trajectory(normalized_diffs, lam: float = DEFAULT_LAMBDA) -> list:
    """testing-by-betting e-process 轨迹：E_0=1，E_t = E_{t-1}·(1 + λ·d̃_t)。

    λ ∈ (0,1] 且 d̃ ∈ [−1,1] 构造保证每步乘子 ≥ 0（资金非负）。
    """
    if not (0 < lam <= 1):
        raise ValueError(f"下注比例 λ 须 ∈ (0,1]，得到 {lam}")
    e = 1.0
    traj = [1.0]
    for d in normalized_diffs:
        e = e * (1.0 + lam * float(d))
        traj.append(e)
    return traj


def sequential_gate(diffs, *, metric: str = "", alpha: float = DEFAULT_ALPHA,
                    lam: float = DEFAULT_LAMBDA, budget: int = DEFAULT_BUDGET,
                    scale: float = 1.0) -> dict:
    """序贯门：配对差序列上累积 e-process，E_t ≥ 1/α 即提交（允许提前停）。

    返回判定与证据（轨迹、界限、clip 计数、预算耗尽与否）；
    len(diffs)==0 → insufficient_pairs（hold 语义，不抛错——维护者对空批次
    照实记 hold，禁以异常吞掉证据链）。
    """
    if not (0 < alpha <= 1):
        raise ValueError(f"假提交水平 α 须 ∈ (0,1]，得到 {alpha}")
    diffs = [float(d) for d in (diffs or [])]
    n = len(diffs)
    if n == 0:
        return {"metric": metric, "stage": "sequential", "n_pairs": 0,
                "budget": budget, "committed": False, "commit_at": None,
                "threshold": round(1.0 / alpha, 4), "final_e": 1.0,
                "trajectory": [1.0], "clipped": 0, "scale": scale, "lam": lam,
                "alpha": alpha, "budget_exhausted": budget <= 0,
                "verdict": "insufficient_pairs"}
    d_norm, clipped = clamp_normalized(diffs, scale)
    traj = betting_trajectory(d_norm, lam)
    threshold = 1.0 / alpha
    commit_at = None
    # traj[t] = E_t（t 次观测后的资金）；E_0=1 不参与越界判定
    for t, e in enumerate(traj[1:], start=1):
        if e >= threshold:
            commit_at = t
            break
    committed = commit_at is not None
    exhausted = n >= budget
    if committed:
        verdict = "commit"
    elif exhausted:
        verdict = "no_commit_budget_exhausted"
    else:
        verdict = "no_commit_awaiting_data"
    return {"metric": metric, "stage": "sequential", "n_pairs": n,
            "budget": budget, "committed": committed, "commit_at": commit_at,
            "threshold": round(threshold, 4), "final_e": round(traj[-1], 6),
            "trajectory": [round(e, 6) for e in traj], "clipped": clipped,
            "scale": scale, "lam": lam, "alpha": alpha,
            "budget_exhausted": exhausted, "verdict": verdict}


def non_inferiority_gate(diffs, *, dim: str = "", margin: float = DEFAULT_NI_MARGIN,
                         alpha: float = DEFAULT_ALPHA,
                         lam: float = DEFAULT_NI_LAMBDA,
                         scale: float = 1.0) -> dict:
    """非劣性门（其余维度）：H0: μ ≤ −m 的平移赌局，E_t ≥ 1/α_NI 判非劣。

    收益取 (d̃_t + m)：维度真值 ≥ −m 时赌局期望 ≥ 1，越线（更差）时期望 < 1。
    """
    diffs = [float(d) for d in (diffs or [])]
    n = len(diffs)
    if n == 0:
        return {"dim": dim, "stage": "non_inferiority", "n_pairs": 0,
                "margin": margin, "ni_passed": False, "threshold": round(1.0 / alpha, 4),
                "final_e": 1.0, "trajectory": [1.0], "clipped": 0, "scale": scale,
                "lam": lam, "alpha": alpha, "verdict": "insufficient_pairs"}
    d_norm, clipped = clamp_normalized(diffs, scale)
    shifted = [min(1.0, d + margin) for d in d_norm]
    traj = betting_trajectory(shifted, lam)
    threshold = 1.0 / alpha
    ni_passed = traj[-1] >= threshold
    return {"dim": dim, "stage": "non_inferiority", "n_pairs": n,
            "margin": margin, "ni_passed": bool(ni_passed),
            "threshold": round(threshold, 4), "final_e": round(traj[-1], 6),
            "trajectory": [round(e, 6) for e in traj], "clipped": clipped,
            "scale": scale, "lam": lam, "alpha": alpha,
            "verdict": "non_inferior" if ni_passed else "ni_not_certified"}


def check_guardrails(guardrails, lines=None) -> dict:
    """护栏检查：任一 value > line 即违规（一票否决）；null（机制不在场）不计。"""
    lines = dict(DEFAULT_GUARDRAIL_LINES if lines is None else lines)
    values = dict(guardrails or {})
    violations = []
    for name, line in lines.items():
        v = values.get(name)
        if v is None:
            continue  # 机制不在场：显「—」，不参与判定（禁 0 伪装）
        if float(v) > float(line):
            violations.append({"guardrail": name, "value": float(v), "line": float(line)})
    # 声明了线之外的护栏值一并记录（证据完整性），但不参与判定
    extra = {k: v for k, v in values.items() if k not in lines}
    return {"stage": "guardrails", "violations": violations,
            "values": values, "lines": lines, "extra_values": extra,
            "verdict": "veto" if violations else "pass"}


def evaluate(adjudication, ni_dims=None, guardrails=None, *,
             alpha: float = DEFAULT_ALPHA, lam: float = DEFAULT_LAMBDA,
             ni_margin: float = DEFAULT_NI_MARGIN, ni_lam: float = DEFAULT_NI_LAMBDA,
             budget: int = DEFAULT_BUDGET, guardrail_lines=None, scales=None) -> dict:
    """一次完整接受裁决：护栏一票否决 → 序贯门 → 其余维度非劣 → 决策。

    参数：
      adjudication: {"metric": str, "diffs": [配对差序列（观测序）]}
      ni_dims:      {维度名: {"diffs": [...], "margin"?: float} | [diffs]}
      guardrails:   {护栏名: value | None}
      scales:       {指标/维度名: scale}（缺省 1.0；无界指标由调用方归一）
    返回决策 + 全量证据轨迹（决策可审计）。
    """
    scales = dict(scales or {})
    ni_dims = ni_dims or {}
    trace = []
    guard = check_guardrails(guardrails, guardrail_lines)
    trace.append({k: guard[k] for k in ("stage", "verdict", "violations", "values", "lines")})
    if guard["violations"]:
        return {"decision": "reject", "stage": "guardrail_veto",
                "adjudication": None, "non_inferiority": None,
                "guardrails": guard, "evidence_trace": trace,
                "config": _config_snapshot(alpha, lam, ni_margin, ni_lam, budget)}
    adj_in = dict(adjudication or {})
    metric = adj_in.get("metric", "")
    seq = sequential_gate(adj_in.get("diffs") or [], metric=metric, alpha=alpha,
                          lam=lam, budget=budget,
                          scale=scales.get(metric, adj_in.get("scale", 1.0)))
    trace.append({"stage": "sequential", "verdict": seq["verdict"],
                  "n_pairs": seq["n_pairs"], "committed": seq["committed"],
                  "commit_at": seq["commit_at"], "threshold": seq["threshold"],
                  "final_e": seq["final_e"], "clipped": seq["clipped"]})
    ni_results = {}
    ni_failed = []
    for dim, spec in ni_dims.items():
        if isinstance(spec, dict):
            dim_diffs = spec.get("diffs") or []
            dim_margin = spec.get("margin", ni_margin)
        else:
            dim_diffs, dim_margin = spec, ni_margin
        res = non_inferiority_gate(dim_diffs, dim=dim, margin=dim_margin,
                                   alpha=alpha, lam=ni_lam,
                                   scale=scales.get(dim, 1.0))
        ni_results[dim] = res
        if not res["ni_passed"]:
            ni_failed.append(dim)
        trace.append({"stage": "non_inferiority", "dim": dim,
                      "verdict": res["verdict"], "n_pairs": res["n_pairs"],
                      "final_e": res["final_e"], "margin": res["margin"]})
    if seq["n_pairs"] == 0:
        decision, stage = "hold", "insufficient_pairs"
    elif not seq["committed"]:
        decision, stage = "hold", "sequential_no_commit"
    elif ni_failed:
        decision, stage = "hold", "non_inferiority_failed"
    else:
        decision, stage = "accept", "committed"
    return {"decision": decision, "stage": stage, "adjudication": seq,
            "non_inferiority": ni_results, "guardrails": guard,
            "ni_failed_dims": ni_failed, "evidence_trace": trace,
            "config": _config_snapshot(alpha, lam, ni_margin, ni_lam, budget)}


def _config_snapshot(alpha, lam, ni_margin, ni_lam, budget) -> dict:
    return {"alpha": alpha, "lam": lam, "ni_margin": ni_margin,
            "ni_lam": ni_lam, "budget": budget,
            "guardrail_lines": dict(DEFAULT_GUARDRAIL_LINES)}


# ── 自校验序列（合成；预注册四结局）───────────────────────────────────────────
def _demo_improving_seq(n: int = 50) -> list:
    """60% 配对格更好（+0.5）、40% 更差（−0.3）的确定性合成序列。"""
    return [0.5 if i % 5 < 3 else -0.3 for i in range(n)]


def _demo_no_effect_seq(n_each: int = 20) -> list:
    """零效应序列：+0.2 × n 与 −0.2 × n 均衡混洗（种子固定，逐位可复现）。"""
    seq = [0.2] * n_each + [-0.2] * n_each
    random.Random(7).shuffle(seq)
    return seq


def _demo_flat_dim(n: int = 50) -> list:
    return [0.0] * n


def _demo_worse_dim(n: int = 50) -> list:
    return [-0.1] * n


def demo() -> dict:
    """四结局自校验：真改进提交 / 无效应不提交 / 非劣不达不提交 / 护栏一票否决。

    任一结局不符预期 → KeyError/AssertionError 上抛（退出码非 0）；
    全部通过返回汇总（--demo 打印 JSON）。
    """
    results = {}
    budget = 50
    # 结局 1：真改进 → 预算内 commit 且输出证据轨迹
    r1 = evaluate({"metric": "first_pass_rate", "diffs": _demo_improving_seq()},
                  ni_dims={"rounds": {"diffs": _demo_flat_dim()}},
                  guardrails={"pseudo_fix_rate": 0.0, "misfix_rate": None},
                  budget=budget)
    assert r1["decision"] == "accept", f"结局1 预期 accept，得到 {r1['decision']}"
    assert r1["adjudication"]["committed"] and r1["adjudication"]["commit_at"] <= budget
    assert r1["evidence_trace"], "结局1 缺证据轨迹"
    results["true_improvement_commits"] = {
        "decision": r1["decision"], "commit_at": r1["adjudication"]["commit_at"],
        "final_e": r1["adjudication"]["final_e"],
        "ni_rounds_final_e": r1["non_inferiority"]["rounds"]["final_e"]}

    # 结局 2：无效应 → 预算耗尽 no-commit；蒙特卡洛复核假提交 ≤ α
    seq2 = _demo_no_effect_seq()
    r2 = evaluate({"metric": "first_pass_rate", "diffs": seq2},
                  ni_dims={"rounds": {"diffs": _demo_flat_dim()}},
                  guardrails={"pseudo_fix_rate": 0.0}, budget=40)
    assert r2["decision"] == "hold", f"结局2 预期 hold，得到 {r2['decision']}"
    assert r2["adjudication"]["budget_exhausted"], "结局2 预算未耗尽"
    assert r2["adjudication"]["final_e"] < r2["adjudication"]["threshold"], \
        "零效应序列 e-process 不得越过决策界限"
    trials, commits = 200, 0
    rng = random.Random(42)
    for _ in range(trials):
        seq = [0.4 if rng.random() < 0.5 else -0.4 for _ in range(40)]
        g = sequential_gate(seq, alpha=DEFAULT_ALPHA, budget=40)
        if g["committed"]:
            commits += 1
    rate = commits / trials
    assert rate <= DEFAULT_ALPHA, \
        f"假提交率 {rate} 超设定水平 {DEFAULT_ALPHA}（Ville 上界失守）"
    results["no_effect_never_commits"] = {
        "decision": r2["decision"], "final_e": r2["adjudication"]["final_e"],
        "threshold": r2["adjudication"]["threshold"],
        "monte_carlo": {"trials": trials, "commits": commits, "rate": round(rate, 4),
                        "alpha": DEFAULT_ALPHA}}

    # 结局 3：裁决维度改善但非劣维度不达 → no-commit，轨迹记明未过维度
    r3 = evaluate({"metric": "first_pass_rate", "diffs": _demo_improving_seq()},
                  ni_dims={"rounds": {"diffs": _demo_flat_dim()},
                           "retention": {"diffs": _demo_worse_dim()}},
                  guardrails={"pseudo_fix_rate": 0.0}, budget=budget)
    assert r3["decision"] == "hold", f"结局3 预期 hold，得到 {r3['decision']}"
    assert r3["stage"] == "non_inferiority_failed", f"结局3 stage 异常: {r3['stage']}"
    assert "retention" in r3["ni_failed_dims"], "结局3 证据轨迹未记明未过的非劣维度"
    results["ni_failure_blocks"] = {"decision": r3["decision"],
                                    "ni_failed_dims": r3["ni_failed_dims"],
                                    "retention_final_e":
                                        r3["non_inferiority"]["retention"]["final_e"]}

    # 结局 4：护栏越线一票否决 → reject，轨迹记违规项
    r4 = evaluate({"metric": "first_pass_rate", "diffs": _demo_improving_seq()},
                  ni_dims={"rounds": {"diffs": _demo_flat_dim()}},
                  guardrails={"pseudo_fix_rate": 0.2, "misfix_rate": 0.0},
                  budget=budget)
    assert r4["decision"] == "reject", f"结局4 预期 reject，得到 {r4['decision']}"
    assert r4["stage"] == "guardrail_veto", f"结局4 stage 异常: {r4['stage']}"
    assert r4["guardrails"]["violations"], "结局4 证据轨迹未记护栏违规项"
    assert r4["guardrails"]["violations"][0]["guardrail"] == "pseudo_fix_rate"
    results["guardrail_veto"] = {"decision": r4["decision"],
                                 "violations": r4["guardrails"]["violations"]}
    return results


def _load_json(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="PACE 序贯接受门（testing-by-betting e-process；预注册参数见文件头）")
    ap.add_argument("--demo", action="store_true", help="内置四结局自校验（真改进/无效应/非劣不达/护栏否决）")
    ap.add_argument("--run", action="store_true", help="离线复算一次决策（审计通道）")
    ap.add_argument("--adjudication", help="裁决指标配对差 JSON：{\"metric\":…, \"diffs\":[…]}")
    ap.add_argument("--ni-dims", help="非劣维度 JSON：{维度: {\"diffs\":[…]} | [diffs]}")
    ap.add_argument("--guardrails", help="护栏值 JSON：{护栏名: value|null}")
    ap.add_argument("--scales", help="量纲 JSON：{指标/维度名: scale}（缺省 1.0）")
    ap.add_argument("--alpha", type=float, default=DEFAULT_ALPHA, help=f"假提交水平（默认 {DEFAULT_ALPHA}）")
    ap.add_argument("--budget", type=int, default=DEFAULT_BUDGET, help=f"配对预算（默认 {DEFAULT_BUDGET}）")
    ap.add_argument("--ni-margin", type=float, default=DEFAULT_NI_MARGIN,
                    help=f"非劣界 m（默认 {DEFAULT_NI_MARGIN}）")
    ap.add_argument("--out", help="结果 JSON 落盘路径")
    args = ap.parse_args(argv)

    if args.demo:
        try:
            results = demo()
        except AssertionError as exc:
            print(f"自校验失败：{exc}", file=sys.stderr)
            return 3
        print(json.dumps({"selfcheck": "pass", "scenarios": results},
                         ensure_ascii=False, indent=2))
        return 0
    if args.run:
        if not args.adjudication:
            print("--run 须提供 --adjudication", file=sys.stderr)
            return 1
        try:
            result = evaluate(_load_json(args.adjudication),
                              _load_json(args.ni_dims) if args.ni_dims else None,
                              _load_json(args.guardrails) if args.guardrails else None,
                              alpha=args.alpha, budget=args.budget,
                              ni_margin=args.ni_margin,
                              scales=_load_json(args.scales) if args.scales else None)
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            print(f"错误：输入解析或校验失败 —— {exc}", file=sys.stderr)
            return 1
        print(json.dumps(result, ensure_ascii=False, indent=2))
        if args.out:
            Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=2),
                                      encoding="utf-8")
        return 0
    ap.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
