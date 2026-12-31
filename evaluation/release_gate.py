#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""release_gate.py — 发布门（候选 harness 提交的 pass/fail 机械判定，fail-closed）。

SPEC: add-canary-release-gate（评测集程序 §13.2 清单交付单元 15；设计稿 §4 L4
「私有金丝雀只在发布门运行，是抗过拟合的最后一道闸」）。

门读三路输入（缺一路即 fail，不猜不补——fail-closed 语义）：
  1. 金丝雀  ：evaluation/canary/set.json 的 active 成员 × 其运行结果
               （--canary-results，运行记录目录/文件，与 evaluation/runs 同形）；
  2. replay  ：月度回放告警（--replay-alert，缺省自动发现 reports/replay_*/
               alert.json 最新一份；回放不伤老行为，设计稿 §6.2 第 3 条）；
  3. L0      ：SWE-bench 外部锚结果（--l0-results，运行记录目录/文件）。

门判定规则（design D2，随协议文档 §4.5 固化）：噪声带取协议 §5.3 实测底线
——格级 verdict 一致率 5/6 → 翻转带 1/6；场景保持率组内 SD 0.102 → 连续
指标带宽 2σ。各源的回归格数超过 max(1, floor(n × 1/6)) 即 fail；金丝雀
保持率均值跌幅 > 2σ 即 fail。金丝雀有效判定覆盖不足集合规模 → 标注
``insufficient`` 并 fail（池不足场景，设计稿 Risks「池不足 → 报告标
insufficient 并 fail-closed」）。非有效信号（framework-error / infra 等）
不计分母、如实单列——与协议 §4 判定口径一致。

报告落 ``evaluation/reports/gate/<批次>/gate_report.json``（design D3：不写
共享 evaluation/runs/；schema 见 evaluation/reports/release_gate_schema.json）。
schema_version 缺省 v2.1；报告含 MDE（本批次可检出的最小效应，设计稿 §6.4
「报告模板强制写」口径）。

用法:
  python3 evaluation/release_gate.py --batch gate-2026Q4-cand1 \
      --candidate agents_v2b --canary-results evaluation/runs/canary_q4 \
      [--replay-alert ...] [--l0-results ...]

退出码: 0 = 门 pass · 3 = 门 fail（判定不过，报告照常落盘）·
        1 = 基架错误（set.json / 参数不可用）· 2 = infra（保留）。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

try:
    from replay_job import file_sha256
except ImportError:  # 以仓库根为 cwd 运行（README 用法姿态）
    from evaluation.replay_job import file_sha256

EVAL_ROOT = Path(__file__).resolve().parent
REPO_ROOT = EVAL_ROOT.parent
DEFAULT_SET = EVAL_ROOT / "canary" / "set.json"
DEFAULT_REPORTS_ROOT = EVAL_ROOT / "reports"

BATCH_RE = re.compile(r"^[\w][\w.\-]*$")
GATE_SCHEMA_VERSION = "1.0"

# ── D2 噪声带（协议 §5.3 可重复性子研究实测底线） ──────────────────────────
CELL_AGREEMENT = round(5 / 6, 4)  # 格级 verdict 一致率 5/6 → 翻转带 1/6
FLIP_BAND = round(1 - CELL_AGREEMENT, 4)
RETENTION_SD = 0.102              # 场景保持率组内 SD
RETENTION_DROP_LIMIT = round(2 * RETENTION_SD, 4)   # 2σ 带宽

# 非有效信号 verdict 面（协议 §4：重放判定不过 ≠ 基架失败，非有效信号不进分母）
NON_SIGNAL_PREFIXES = ("framework-error", "ruler-invalid", "ruler-mismatch",
                       "infra")

VALID_VERDICTS = ("pass", "fail")


def allowed_regressions(n: int) -> int:
    """噪声带容许翻转数：max(1, floor(n × 1/6))——单格翻转在任何规模下都
    不单独触发（二元 verdict 在 n=30 的 CI 半宽 ±15–20 点，协议 §5.3）。"""
    return max(1, int(n * FLIP_BAND))


# ── 输入装载 ───────────────────────────────────────────────────────────────


def _is_non_signal(verdict: str) -> bool:
    return any(str(verdict).startswith(p) for p in NON_SIGNAL_PREFIXES)


def load_results(path: Path) -> list | None:
    """运行结果装载（目录扫 *.json / 单文件 JSON 对象或列表）；坏记录跳过
    + stderr 警告（与聚合器同一容错纪律）。格 ID 取 spec/cell/instance_id。"""
    try:
        if path.is_dir():
            payloads = []
            for p in sorted(path.glob("*.json")):
                try:
                    payloads.append(json.loads(p.read_text(encoding="utf-8")))
                except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
                    print(f"警告: 跳过 {p.name}（{e}）", file=sys.stderr)
            records = payloads
        else:
            records = [json.loads(path.read_text(encoding="utf-8"))]
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        print(f"结果读取/解析失败: {path}: {e}", file=sys.stderr)
        return None
    flat = []
    for r in records if isinstance(records, list) else [records]:
        if isinstance(r, list):
            flat.extend(r)
        elif isinstance(r, dict):
            flat.append(r)
        else:
            print(f"警告: 跳过非对象结果条目", file=sys.stderr)
    out = []
    for r in flat:
        if not isinstance(r, dict):
            continue
        cell = str(r.get("spec") or r.get("cell") or r.get("instance_id") or "").strip()
        if not cell:
            print(f"警告: 跳过缺格 ID 的结果条目", file=sys.stderr)
            continue
        out.append({"cell": cell, "verdict": r.get("verdict"), "raw": r})
    return out


def summarize_source(name: str, results: list | None) -> dict:
    """单源结果 → {valid, regressed, unresolved, missing}（非有效信号不进
    分母；missing = 输入缺席/不可读，fail-closed 面）。"""
    if results is None:
        return {"valid": [], "regressed": [], "unresolved": [], "missing": True}
    valid, regressed, unresolved = [], [], []
    for r in results:
        v = str(r.get("verdict") or "").strip()
        if v in VALID_VERDICTS:
            valid.append(r)
            if v == "fail":
                regressed.append(r["cell"])
        elif v:
            unresolved.append(f"{r['cell']}:{v}")
        else:
            unresolved.append(f"{r['cell']}:<缺verdict>")
    return {"valid": valid, "regressed": sorted(set(regressed)),
            "unresolved": sorted(unresolved), "missing": False}


def cell_retention(raw: dict) -> float | None:
    """格级场景保持率：frozen/replay pass n 比值（L1 口径）或显式
    scenario_retention 字段；不可得 → None（advisory 面「—」，不 0 伪装）。"""
    v = raw.get("scenario_retention")
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    fp, rp = raw.get("frozen_pass_n"), raw.get("replay_pass_n")
    if isinstance(fp, (int, float)) and isinstance(rp, (int, float)) and fp:
        return float(rp) / float(fp)
    return None


def load_replay_alert(path: str | None, reports_root: Path):
    """replay 告警装载：显式路径优先；缺省自动发现 reports/replay_*/alert.json
    最新一份（目录名字典序 = 月度时序）。返回 (alert dict|None, resolved path|None)。"""
    if path:
        p = Path(path)
        try:
            alert = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
            print(f"--replay-alert 读取/解析失败: {p}: {e}", file=sys.stderr)
            return None, p
        return (alert if isinstance(alert, dict) else None), p
    cands = sorted(reports_root.glob("replay_*/alert.json"))
    if not cands:
        return None, None
    latest = cands[-1]
    try:
        alert = json.loads(latest.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        print(f"警告: replay alert 读取失败 {latest}: {e}", file=sys.stderr)
        return None, latest
    return (alert if isinstance(alert, dict) else None), latest


# ── 门判定 ─────────────────────────────────────────────────────────────────


def evaluate(set_data: dict, set_sha: str, set_path: Path, canary: dict,
             replay_alert: dict | None, replay_path: Path | None,
             l0: dict, l0_path: Path | None, batch: str, candidate: str) -> dict:
    """机械门判定：reasons 空即 pass；任何缺口都是 fail（fail-closed）。"""
    reasons: list = []
    members = [m for m in set_data["members"] if m.get("status") != "released"]
    active_ids = {m["id"] for m in members}
    member_by_id = {m["id"]: m for m in members}

    # 1) 金丝雀：有效判定覆盖 + 回归带 + 保持率带
    canary_valid = [r for r in canary["valid"] if r["cell"] in active_ids]
    off_set = sorted({r["cell"] for r in canary["valid"] if r["cell"] not in active_ids})
    if off_set:
        print(f"警告: {len(off_set)} 格结果不在金丝雀集合内（不计入判定）: "
              f"{', '.join(off_set[:8])}", file=sys.stderr)
    covered = sorted({r["cell"] for r in canary_valid})
    insufficient = len(covered) < len(active_ids)
    regressed = [c for c in canary["regressed"] if c in active_ids]
    allowed = allowed_regressions(len(active_ids))
    if insufficient:
        reasons.append("insufficient")
    if len(regressed) > allowed:
        reasons.append("canary_regressed")

    rets = [cell_retention(r["raw"]) for r in canary_valid]
    rets = [x for x in rets if x is not None]
    retention_block = {"n": len(rets), "mean": None, "drop": None,
                       "drop_limit": RETENTION_DROP_LIMIT}
    if rets:
        mean = round(sum(rets) / len(rets), 4)
        drop = round(1.0 - mean, 4)
        retention_block["mean"], retention_block["drop"] = mean, drop
        if drop > RETENTION_DROP_LIMIT:
            reasons.append("canary_retention_drop")

    # 2) replay：alert 缺失即 fail（fail-closed），回归带同口径
    if replay_alert is None:
        reasons.append("missing_input:replay")
        replay_block = {"alert_path": str(replay_path) if replay_path else None,
                        "month": None, "sampled_n": None, "regressed": None,
                        "regressed_n": None, "allowed_regressions": None}
    else:
        sampled = replay_alert.get("sampled") or []
        rep_regressed = replay_alert.get("regressed") or []
        rep_n = len(sampled) if isinstance(sampled, list) else 0
        rep_allowed = allowed_regressions(rep_n)
        regressed_n = (len(rep_regressed) if isinstance(rep_regressed, list)
                       else replay_alert.get("regressed_n"))
        if isinstance(regressed_n, (int, float)) and regressed_n > rep_allowed:
            reasons.append("replay_regressed")
        replay_block = {"alert_path": str(replay_path),
                        "month": replay_alert.get("month"),
                        "sampled_n": rep_n,
                        "regressed": rep_regressed if isinstance(rep_regressed, list) else None,
                        "regressed_n": regressed_n,
                        "allowed_regressions": rep_allowed}

    # 3) L0：结果缺失/不可读即 fail（fail-closed），回归带同口径
    if l0_path is None or l0.get("missing"):
        reasons.append("missing_input:l0")
        l0_block = {"results_path": None, "valid_n": 0, "regressed": [],
                    "regressed_n": 0, "allowed_regressions": None,
                    "unresolved": []}
    else:
        l0_allowed = allowed_regressions(len(l0["valid"]))
        if len(l0["regressed"]) > l0_allowed:
            reasons.append("l0_regressed")
        l0_block = {"results_path": str(l0_path), "valid_n": len(l0["valid"]),
                    "regressed": l0["regressed"], "regressed_n": len(l0["regressed"]),
                    "allowed_regressions": l0_allowed,
                    "unresolved": l0["unresolved"]}

    canary_block = {
        "set_path": str(set_path), "set_sha256": set_sha,
        "set_quarter": set_data.get("quarter"),
        "active_n": len(active_ids), "results_n": len(canary_valid),
        "covered_n": len(covered), "missing_n": len(active_ids) - len(covered),
        "regressed": regressed, "regressed_n": len(regressed),
        "allowed_regressions": allowed,
        "unresolved": canary["unresolved"], "off_set_cells": off_set,
        "retention": retention_block,
    }
    return {
        "schema_version": GATE_SCHEMA_VERSION,
        "kind": "release_gate",
        "batch": batch,
        "candidate": candidate or None,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "gate": "fail" if reasons else "pass",
        "reasons": reasons,
        "insufficient": insufficient,
        "noise_band": {
            "cell_agreement": CELL_AGREEMENT,
            "cell_flip_band": FLIP_BAND,
            "retention_within_sd": RETENTION_SD,
            "retention_drop_limit": RETENTION_DROP_LIMIT,
            "allowed_regressions_rule": "max(1, floor(n × flip_band))",
            "source": "协议 §5.3 可重复性子研究（格级 verdict 一致率 5/6、"
                      "场景保持率组内 SD 0.102）",
        },
        "canary": canary_block,
        "replay": replay_block,
        "l0": l0_block,
        "mde": {
            "verdict": "1 格（任何规模下单格翻转不单独触发）",
            "retention": RETENTION_DROP_LIMIT,
            "note": "本批次可检出的最小效应（设计稿 §6.4 报告强制口径）",
        },
        "_member_index": member_by_id,   # 内部用，落盘前剔除
    }


# ── main ───────────────────────────────────────────────────────────────────


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="发布门：金丝雀 / replay / L0 三路结果 → pass/fail 机械判定（fail-closed）")
    ap.add_argument("--batch", required=True, help="批次名（报告落 reports/gate/<批次>/）")
    ap.add_argument("--candidate", help="候选 harness 提交标识（记入门报告）")
    ap.add_argument("--set", default=str(DEFAULT_SET), help="金丝雀集 set.json")
    ap.add_argument("--canary-results", required=True,
                    help="金丝雀格运行结果（目录或文件；缺/覆盖不足 → insufficient fail）")
    ap.add_argument("--replay-alert", help="月度回放告警 JSON（缺省自动发现最新 replay_*/alert.json）")
    ap.add_argument("--l0-results", help="L0 外部锚（SWE-bench）运行结果（目录或文件）")
    ap.add_argument("--reports-root", default=str(DEFAULT_REPORTS_ROOT))
    args = ap.parse_args(argv)

    if not BATCH_RE.match(args.batch or ""):
        print(f"--batch 非法（须为 [\\w.-]+，实际 {args.batch!r}）", file=sys.stderr)
        return 1
    set_path = Path(args.set)
    if not set_path.is_file():
        print(f"set.json 不存在: {set_path}（先经 canary.py sample 建集）", file=sys.stderr)
        return 1
    try:
        set_data = json.loads(set_path.read_text(encoding="utf-8"))
        if not isinstance(set_data, dict) or not isinstance(set_data.get("members"), list):
            raise ValueError("非对象或缺 members 列表")
    except (OSError, UnicodeDecodeError, json.JSONDecodeError, ValueError) as e:
        print(f"set.json 不可用: {set_path}: {e}", file=sys.stderr)
        return 1
    set_sha = file_sha256(set_path)

    canary_results = load_results(Path(args.canary_results))
    if canary_results is None:
        return 1
    canary = summarize_source("canary", canary_results)

    l0_path = Path(args.l0_results) if args.l0_results else None
    l0 = summarize_source("l0", load_results(l0_path) if l0_path else None)

    reports_root = Path(args.reports_root)
    replay_alert, replay_path = load_replay_alert(args.replay_alert, reports_root)

    report = evaluate(set_data, set_sha, set_path, canary, replay_alert,
                      replay_path, l0, l0_path, args.batch, args.candidate)
    report.pop("_member_index", None)

    batch_dir = reports_root / "gate" / args.batch
    batch_dir.mkdir(parents=True, exist_ok=True)
    out = batch_dir / "gate_report.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                   encoding="utf-8")

    print(json.dumps({"gate_report": str(out), "gate": report["gate"],
                      "reasons": report["reasons"],
                      "insufficient": report["insufficient"],
                      "canary_regressed_n": report["canary"]["regressed_n"],
                      "active_n": report["canary"]["active_n"]},
                     ensure_ascii=False))
    return 0 if report["gate"] == "pass" else 3


if __name__ == "__main__":
    sys.exit(main())
