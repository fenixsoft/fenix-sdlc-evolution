#!/usr/bin/env python3
"""baseline_report.py — 批次 Markdown 报告（每格明细 + 按臂/按组汇总 + 噪声底线 + 基架健康）。

输入：runs 目录（run_replay/run_swebench 运行记录 JSON）+ 可选批次账本 progress.jsonl。
输出：Markdown 到 --out；数据同源于 aggregate_metrics / repeatability，不另算口径。

用法：python3 evaluation/baseline_report.py --runs evaluation/runs \\
          --ledger evaluation/runs/batch_p1_baseline/progress.jsonl --out evaluation/baseline_report.md
"""
from __future__ import annotations

import argparse
import json
import re
import statistics
import sys
import time
from pathlib import Path

EVAL_ROOT = Path(__file__).resolve().parent
try:
    from aggregate_metrics import is_infra, load_runs, retention_fraction, token_total, spec_level, period_level
    from repeatability import analyze
except ImportError:
    from evaluation.aggregate_metrics import is_infra, load_runs, retention_fraction, token_total, spec_level, period_level
    from evaluation.repeatability import analyze


def _n(v, dash="—"):
    return dash if v is None else v


def _cost_from_artifacts(rec) -> float | None:
    """运行记录无 cost_usd 字段（基架早期版本）时，从归档的沙箱 STATE.md 回填 _cost_usd。"""
    if rec.get("cost_usd") is not None:
        return rec.get("cost_usd")
    log = rec.get("daemon_log")
    if not log or not rec.get("run_id"):
        return None
    # artifacts 目录 = runs/<run_id>.artifacts（run_batch 归档），与 daemon.log 同目录
    st = Path(log).parent / f"{rec['run_id']}.artifacts" / "STATE.md"
    if not st.is_file():
        return None
    m = re.search(r"^- _cost_usd:\s*([0-9.]+)", st.read_text(encoding="utf-8", errors="ignore"), re.M)
    return float(m.group(1)) if m else None


def _cell_rows(records, ledger_rows) -> list:
    led = {}
    for r in ledger_rows:
        if r.get("run_record"):
            led[Path(r["run_record"]).name] = r
    rows = []
    for r in sorted(records, key=lambda x: (str(x.get("group")), str(x.get("spec")))):
        name = f"{r.get('run_id')}.json"
        L = led.get(name, {})
        missing = [sc["scenario"] for sc in (r.get("scenario_results") or [])
                   if isinstance(sc, dict) and sc.get("frozen") == "pass" and sc.get("replay") is None]
        rows.append({
            "cost": _cost_from_artifacts(r),
            "regressed_missing": len(missing),
            "parked": r.get("parked_reason") if r.get("blocked_parked") else None,
            "spec": r.get("spec") or r.get("instance_id"), "arm": r.get("arm"), "group": r.get("group"),
            "verdict": r.get("verdict"), "status": r.get("daemon_final_status"), "rounds": r.get("rounds"),
            "tok_in": (r.get("tokens") or {}).get("in"), "tok_out": (r.get("tokens") or {}).get("out"),
            "wall": r.get("wallclock"), "frozen": r.get("frozen_pass_n"),
            "regressed": len(r.get("regressed_scenarios") or []),
            "retention": retention_fraction(r), "rerun": r.get("rerun"), "timed_out": r.get("timed_out"),
            "blocked_parked": r.get("blocked_parked"), "inferred": (r.get("ruler") or {}).get("inferred_all_pass"),
            "consumed": (r.get("ruler") or {}).get("consumed_n"), "executed": (r.get("ruler") or {}).get("executed_n"),
            "frozen_set": (r.get("ruler") or {}).get("frozen_set_n"), "load1": L.get("load1_start"),
            "reason": (r.get("reason") or "")[:60],
        })
    return rows


def render(records, ledger_rows, title: str, meta: dict) -> str:
    spec, _ = spec_level(records)
    period = period_level(records)
    rep = analyze(records)
    rows = _cell_rows(records, ledger_rows)
    out = [f"# {title}", "",
           f"> 生成 {time.strftime('%Y-%m-%d %H:%M:%S')} · 运行记录 {len(records)} 条 · " + " · ".join(f"{k}={v}" for k, v in meta.items()), ""]
    # 每格明细
    out += ["## 每格明细", "",
            "| 组 | spec | arm | verdict | daemon 终态 | rounds | tok in | tok out | $ | 墙钟 s | 期望 pass | 回归(失败/缺失) | 保持率 | 消费/执行/冻结 | 停靠 | 推断 | rerun | load1 | 备注 |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        cost = r.get("cost")
        out.append(f"| {r['group'] or '?'} | `{r['spec']}` | {r['arm']} | **{r['verdict']}** | {r['status']} | "
                   f"{_n(r['rounds'])} | {_n(r['tok_in'])} | {_n(r['tok_out'])} | {('%.2f' % cost) if isinstance(cost, (int, float)) else '—'} | {_n(r['wall'])} | {_n(r['frozen'])} | "
                   f"{r['regressed']}({r['regressed'] - r['regressed_missing']}/{r['regressed_missing']}) | {_n(r['retention'])} | {_n(r['consumed'])}/{_n(r['executed'])}/{_n(r['frozen_set'])} | "
                   f"{r.get('parked') or ''} | {'是' if r['inferred'] else ''} | {'✓' if r['rerun'] else ''} | {_n(r['load1'], '')} | {r['reason']} |")
    # 按臂
    out += ["", "## 按臂汇总（首轮口径：非 rerun、非 infra、verdict∈{pass,fail}）", "",
            "| arm | runs | 有效格 | first_pass_rate | 场景保持率均值 | rounds p50/p90 | 墙钟 p50 s | tokens p50 | breaker | blocked 停靠 | ruler-mismatch |",
            "|---|---|---|---|---|---|---|---|---|---|---|"]
    for arm, s in spec.items():
        rd, wl, tk = s.get("rounds") or {}, s.get("wallclock") or {}, s.get("tokens") or {}
        out.append(f"| {arm} | {s['n_runs']} | {s['n_valid']} | {_n(s['first_pass_rate'])} | {_n(s.get('scenario_retention_mean'))} | "
                   f"{_n(rd.get('median'))}/{_n(rd.get('p90'))} | {_n(wl.get('median'))} | {_n(tk.get('median'))} | "
                   f"{_n(s['breaker_rate'])} | {s.get('blocked_parked_n')} | {s.get('ruler_mismatch_n')} |")
        for g, gb in (s.get("group_breakdown") or {}).items():
            out.append(f"| ↳ {g} 组 | | {gb['n']} | {gb['first_pass_rate']} | | | | | | | |")
    # 周期级
    costs = [r["cost"] for r in rows if isinstance(r.get("cost"), (int, float))]
    out += ["", f"成本（沙箱 STATE `_cost_usd` 合计，{len(costs)}/{len(rows)} 格有读数）：**${sum(costs):.2f}**，"
                f"中位 ${statistics.median(costs):.2f}/格" if costs else "", ""] if costs else []
    out += ["", "## 结局分布", ""]
    out.append("| 指标 | 值 |")
    out.append("|---|---|")
    for k in ("total_runs", "verdict_pass", "verdict_fail", "infra_failures", "rerun_count",
              "verdict_ruler_mismatch", "verdict_ruler_invalid", "verdict_framework_error", "blocked_parked"):
        out.append(f"| {k} | {period.get(k)} |")
    out.append(f"| daemon 终态分布 | {period.get('daemon_final_status_dist')} |")
    # 可重复性
    out += ["", "## 可重复性（噪声底线）", ""]
    if rep["n_cells_repeated"]:
        out += [f"- 重复格 {rep['n_cells_repeated']}（运行 {rep['n_runs_in_repeated_cells']}）：格级 verdict 一致率 **{rep['cell_verdict_agreement']}**；"
                f"场景保持率组内 SD **{rep['retention_within_sd']}**（组间 {rep['retention_between_sd']}）；rounds 组内 SD {rep['rounds_within_sd']}；墙钟组内 SD {rep['wallclock_within_sd']}",
                "", "| 组 | spec | verdicts | 保持率 | rounds | 终态 |", "|---|---|---|---|---|---|"]
        for c in rep["cells"]:
            out.append(f"| {c['group'] or '?'} | `{c['spec']}` | {c['verdicts']} | {c['retention']} | {c['rounds']} | {c['final_status']} |")
    else:
        out.append("- 无重复格（单次运行批次）。")
    out += ["", f"> {rep['note']}", ""]
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="批次 Markdown 报告")
    ap.add_argument("--runs", required=True)
    ap.add_argument("--ledger", help="批次账本 progress.jsonl（补 load1 / rerun 关联）")
    ap.add_argument("--out", required=True)
    ap.add_argument("--title", default="P1 baseline 报告")
    ap.add_argument("--meta", default="", help="附加元数据 k=v,k=v")
    args = ap.parse_args(argv)
    records = load_runs(Path(args.runs))
    ledger_rows = []
    if args.ledger and Path(args.ledger).is_file():
        ledger_rows = [json.loads(l) for l in Path(args.ledger).read_text(encoding="utf-8").splitlines() if l.strip()]
    meta = dict(kv.split("=", 1) for kv in args.meta.split(",") if "=" in kv)
    md = render(records, ledger_rows, args.title, meta)
    Path(args.out).write_text(md, encoding="utf-8")
    print(f"报告写出: {args.out}（{len(records)} 条记录）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
