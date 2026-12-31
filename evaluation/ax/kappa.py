#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AX 锚定集加权 Cohen's κ（SPEC add-ax-rubric-audit 任务 2.2；design D1）。

对 ``anchor_set.jsonl`` 的 judge 临时分 × 人工分逐维算加权 Cohen's κ（序数
1–5 量表，默认二次权 quadratic；可 ``--weight linear|none``）。

口径（rubric §4.5 / design D1）：

- **缺人工分 → κ = null**：锚定集当前 ``human_rated: false``（人工评分不是
  实现任务），κ 输出 ``null`` 并在报告标注「待人工评分」——null 是有效
  口径，退出码仍为 0，禁止以 0 分或空算伪装；
- ** rated 对不足（<2）→ 该维 κ = null**（κ 无定义）；
- **κ ≥ 0.7** 量表可用；**κ < 0.7 → rubric 回炉**（design Risks：judge 漂移
  防线）；判定取四维 κ 的最小值（短板决定量表可信度）。

κ 定义（k=5 类，O 观测频次矩阵，E = 行边际 × 列边际 / N）::

    κ = 1 − Σ w_ij·O_ij / Σ w_ij·E_ij
    w_ij: quadratic → ((i−j)/(k−1))² ；linear → |i−j|/(k−1) ；none → 0/1

退出码：``0`` 正常（含全 null）；``1`` 契约 / 基架错误（文件缺失、非 JSON
行、分数越界）。零第三方依赖，可独立导入。
"""

from __future__ import annotations

import argparse
import datetime
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from judge import DIMS  # noqa: E402（单源四维目录）

K = 5  # 量表类数（1–5）
KAPPA_THRESHOLD = 0.7  # rubric §4.5：κ ≥ 0.7 量表可用
WEIGHTS = ("quadratic", "linear", "none")


class KappaError(Exception):
    """契约 / 基架错误（退出码 1 的语义）。"""


def _weight(w_kind: str, i: int, j: int) -> float:
    if w_kind == "none":
        return 0.0 if i == j else 1.0
    if w_kind == "linear":
        return abs(i - j) / (K - 1)
    return ((i - j) / (K - 1)) ** 2  # quadratic（默认，序数量表标准权）


def weighted_kappa(pairs: list, w_kind: str = "quadratic") -> float | None:
    """加权 Cohen's κ。pairs = [(judge 分, human 分), ...]（均 1–5）。

    ``n < 2`` 或期望权重和退化（≤0）→ None（κ 无定义，禁 0 伪装）。
    """
    n = len(pairs)
    if n < 2:
        return None
    obs = [[0] * K for _ in range(K)]
    for x, y in pairs:
        if not (isinstance(x, int) and isinstance(y, int)
                and 1 <= x <= K and 1 <= y <= K):
            raise KappaError(f"κ 输入分数越界: ({x!r}, {y!r})（须 1–5 整数）")
        obs[x - 1][y - 1] += 1
    row = [sum(obs[i]) for i in range(K)]
    col = [sum(obs[i][j] for i in range(K)) for j in range(K)]
    w_obs = w_exp = 0.0
    for i in range(K):
        for j in range(K):
            w = _weight(w_kind, i, j)
            w_obs += w * obs[i][j]
            w_exp += w * row[i] * col[j] / n
    if w_exp <= 0:
        return None  # 完全退化（如全部落在零权格）→ κ 无定义
    return 1.0 - w_obs / w_exp


def read_anchor(path: Path) -> list:
    try:
        raw = path.read_text(encoding="utf-8")
    except OSError as e:
        raise KappaError(f"锚定集不可读: {path} ({e})")
    entries = []
    for ln in raw.splitlines():
        ln = ln.strip()
        if not ln:
            continue
        try:
            entry = json.loads(ln)
        except ValueError:
            raise KappaError(f"锚定集存在非 JSON 行: {ln[:80]}…")
        if isinstance(entry, dict):
            entries.append(entry)
    if not entries:
        raise KappaError(f"锚定集为空: {path}")
    return entries


def kappa_report(entries: list, w_kind: str = "quadratic") -> dict:
    """锚定集 → 逐维 κ + 汇总判定（null 是有效口径）。"""
    total = len(entries)
    rated = [e for e in entries if e.get("human_rated") is True
             and isinstance(e.get("human_scores"), dict)]
    flagged = [e for e in entries if e.get("judge_security_flag")]
    dims_out = {}
    for dim in DIMS:
        pairs = []
        for e in rated:
            js, hs = e.get("judge_scores"), e.get("human_scores")
            jv, hv = (js or {}).get(dim), (hs or {}).get(dim)
            if isinstance(jv, int) and isinstance(hv, int):
                pairs.append((jv, hv))
        try:
            kappa = weighted_kappa(pairs, w_kind)
        except KappaError as e:
            raise KappaError(f"维度 {dim}: {e}")
        entry = {"dim": dim, "n_rated_pairs": len(pairs), "weight": w_kind,
                 "kappa": round(kappa, 4) if kappa is not None else None}
        if kappa is None:
            entry["reason"] = ("锚定集无人工评分（待人工评分）"
                               if not rated else
                               f"该维可比对人工分不足 2 对（现 {len(pairs)}）")
        dims_out[dim] = entry
    kappas = [d["kappa"] for d in dims_out.values() if d["kappa"] is not None]
    kappa_min = min(kappas) if kappas else None
    kappa_mean = (round(sum(kappas) / len(kappas), 4)
                  if len(kappas) == len(DIMS) else None)
    if kappa_min is None:
        verdict = "pending_human_rating"
        verdict_note = ("锚定集尚无可用人工评分：κ 输出 null，待锚定集人工评分"
                        "到齐后重跑（design D1：人工评分不是实现任务）")
    elif kappa_min < KAPPA_THRESHOLD:
        verdict = "below_threshold"
        verdict_note = (f"κ_min={kappa_min} < {KAPPA_THRESHOLD}：rubric 回炉"
                        "（修订锚点后重新校准，design Risks judge 漂移防线）")
    else:
        verdict = "calibrated"
        verdict_note = (f"κ_min={kappa_min} ≥ {KAPPA_THRESHOLD}：量表可用"
                        "（按季重校准防 judge 漂移）")
    return {"schema": "ax-kappa-v1", "weight": w_kind,
            "anchor_total": total, "human_rated": len(rated),
            "security_flagged": len(flagged),
            "kappa_by_dim": dims_out, "kappa_min": kappa_min,
            "kappa_mean": kappa_mean, "threshold": KAPPA_THRESHOLD,
            "verdict": verdict, "verdict_note": verdict_note,
            "generated_at": datetime.datetime.now(
                datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}


def render_md(report: dict) -> str:
    """κ 报告 → Markdown（报告正文中文）。"""
    lines = [
        "# AX 锚定集 κ 校准报告", "",
        f"- 权：`{report['weight']}`（序数 1–5）｜阈值：κ ≥ {report['threshold']}",
        f"- 锚定集：{report['anchor_total']} 条｜人工评分："
        f"{report['human_rated']} 条｜Security 门命中："
        f"{report['security_flagged']} 条",
        f"- 生成时间：{report['generated_at']}", "",
        "| 维度 | 可比对人工分对 | 加权 κ |", "|---|---|---|",
    ]
    for d in report["kappa_by_dim"].values():
        lines.append(f"| {d['dim']} | {d['n_rated_pairs']} | "
                     f"{d['kappa'] if d['kappa'] is not None else 'null'} |")
    lines += ["", f"**κ_min**：{report['kappa_min'] if report['kappa_min'] is not None else 'null'}",
              "", f"**结论**：{report['verdict_note']}"]
    if report["verdict"] == "pending_human_rating":
        lines += ["", "> 待人工评分：锚定集条目 `human_rated: false`，按协议"
                  "完成人工评分后重跑本工具回填 κ。"]
    return "\n".join(lines) + "\n"


def self_validate() -> dict:
    """`--validate`：离线自检（手算值锁定 κ 数学 + null 口径）。"""
    assert weighted_kappa([(1, 1), (2, 2)]) == 1.0  # 完全一致
    # 二类线性权手算：O=[[1,1],[0,2]] → κ = 1 − 1/2 = 0.5
    got = weighted_kappa([(1, 1), (1, 2), (2, 2), (2, 2)], "linear")
    assert abs(got - 0.5) < 1e-9, got
    assert weighted_kappa([(3, 3)]) is None  # n<2 → null
    # 全部未人工评分 → 全维 null + pending_human_rating
    entries = [{"human_rated": False, "judge_scores": {d: 3 for d in DIMS}}
               for _ in range(3)]
    rep = kappa_report(entries)
    assert rep["verdict"] == "pending_human_rating"
    assert all(d["kappa"] is None for d in rep["kappa_by_dim"].values())
    # 人工分在场 → κ 可算且判定按 κ_min
    entries2 = [{"human_rated": True,
                 "judge_scores": {"clarity": 1, "actionability": 1,
                                  "fidelity": 1, "efficiency": 1},
                 "human_scores": {"clarity": 1, "actionability": 1,
                                  "fidelity": 1, "efficiency": 1}},
                {"human_rated": True,
                 "judge_scores": {"clarity": 2, "actionability": 2,
                                  "fidelity": 2, "efficiency": 2},
                 "human_scores": {"clarity": 2, "actionability": 2,
                                  "fidelity": 2, "efficiency": 2}}]
    rep2 = kappa_report(entries2, "linear")
    assert rep2["verdict"] == "calibrated", rep2
    assert rep2["kappa_by_dim"]["clarity"]["kappa"] == 1.0
    # 分歧在场 → κ=0 触发 rubric 回炉分支
    entries3 = [{"human_rated": True,
                 "judge_scores": {"clarity": 1, "actionability": 1,
                                  "fidelity": 1, "efficiency": 1},
                 "human_scores": {"clarity": 1, "actionability": 1,
                                  "fidelity": 1, "efficiency": 2}},
                {"human_rated": True,
                 "judge_scores": {"clarity": 2, "actionability": 2,
                                  "fidelity": 2, "efficiency": 2},
                 "human_scores": {"clarity": 2, "actionability": 2,
                                  "fidelity": 2, "efficiency": 2}}]
    rep3 = kappa_report(entries3, "linear")
    assert rep3["verdict"] == "below_threshold", rep3
    assert rep3["kappa_by_dim"]["efficiency"]["kappa"] == 0.0
    return {"validate": "ok",
            "cases": ["κ=1 一致", "κ=0.5 手算锁定", "n<2 null",
                      "全未评分 → null+pending", "人工分在场 → calibrated",
                      "分歧 → below_threshold"]}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="AX 锚定集加权 Cohen's κ（缺人工分 → null 并提示待评分）")
    ap.add_argument("--anchor", help="anchor_set.jsonl 路径")
    ap.add_argument("--weight", choices=WEIGHTS, default="quadratic",
                    help="κ 权重（默认 quadratic，序数量表标准权）")
    ap.add_argument("--out", help="结果 JSON 落盘路径")
    ap.add_argument("--md", help="Markdown 报告落盘路径")
    ap.add_argument("--validate", action="store_true", help="离线自检")
    args = ap.parse_args(argv)

    if args.validate:
        try:
            print(json.dumps(self_validate(), ensure_ascii=False))
            return 0
        except (KappaError, AssertionError) as e:
            print(f"kappa --validate 失败: {e}", file=sys.stderr)
            return 1
    if not args.anchor:
        print("kappa 错误: 需 --anchor <anchor_set.jsonl>", file=sys.stderr)
        return 1
    try:
        report = kappa_report(read_anchor(Path(args.anchor)), args.weight)
    except KappaError as e:
        print(f"kappa 错误: {e}", file=sys.stderr)
        return 1
    payload = json.dumps(report, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(payload + "\n", encoding="utf-8")
    if args.md:
        Path(args.md).parent.mkdir(parents=True, exist_ok=True)
        Path(args.md).write_text(render_md(report), encoding="utf-8")
    print(payload)
    return 0


if __name__ == "__main__":
    sys.exit(main())
