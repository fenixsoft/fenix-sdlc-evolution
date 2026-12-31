#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""归档回填：对 fenix-harness 检出的 spec/archive/ 离线回填 v3 结果层字段。

SPEC: add-metrics-v3-outcome-product-layers（任务 3.1/3.2，design D4）。

用法：
    python3 evaluation/backfill_archive.py --fenixd-root <检出根> \
        [--out-dir evaluation/reports/archive_backfill]

输入（对外部检出**只读**——D4：不写 fenixd 检出内任何文件）：
- ``<root>/spec/archive/``：每子目录 = 一条归档 SPEC。目录名形如
  ``YYYY-MM-DD-<spec 名>``（无日期前缀的目录归档日期记 null）。读取目录
  内 ``.spec.yaml`` 的 ``created``（日历日）元数据；
- ``<root>/.fenix/STATE.md``：在飞 SPEC 状态快照（parse_state 解析）——
  贡献 flow_wip、rework 分母（_impl_run_budget_used）、交接代理 STATE 事件
  通道（_inconclusive_attempts / _review_rejection_class）与自主完成判定；
- ``<root>/.fenix/admin_alerts.json``：人工触点（spec 关联告警）与停滞
  事件（signal_type=run_stall_budget_warning）。

合成运行记录（arm="archive"）：lead_time 口径为**日历天粒度**——.spec.yaml
``created`` → 归档目录日期，以秒计入分布（回填口径；运行记录口径为
lead_time_seconds 字段，度量字典 v3 分口径登记）。归档 SPEC 无 tokens /
verdict / 交接事件留痕，对应字段按 D2 纪律输出 null 并以覆盖率标注，
绝不 0 伪装。

输出（落本仓库 --out-dir，默认 evaluation/reports/archive_backfill/）：
- ``archive_backfill_metrics.json``：v3 四段（v3_sections）+ archive_count
  + fenixd_root；
- ``archive_backfill_report.md``：字段覆盖率表（有值条目/候选条目）+
  结果层字段表 + 交接代理表 + 护栏表 + SPEC 类型分布。

退出码：0 成功；2 = fenixd 根/归档目录不存在或无有效归档。
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, datetime
from pathlib import Path

try:
    from metrics_v3 import parse_state, spec_type, v3_sections
except ImportError:  # 脚本直跑（sys.path[0]=evaluation/）之外的包式导入回退
    from evaluation.metrics_v3 import parse_state, spec_type, v3_sections

ARCHIVE_DIR_DATE = re.compile(r"^(\d{4}-\d{2}-\d{2})-(.+)$")
STALL_SIGNAL = "run_stall_budget_warning"


def parse_spec_yaml(path: Path) -> dict:
    """.spec.yaml 最小行解析（schema/created/title/mode 等顶层标量键）。"""
    out: dict = {}
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^([A-Za-z_][A-Za-z0-9_]*):\s*(.*?)\s*$", line)
            if m and not line.startswith((" ", "\t", "-")):
                out[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    except OSError:
        pass
    return out


def parse_date(s) -> date | None:
    if not isinstance(s, str):
        return None
    try:
        return date.fromisoformat(s.strip()[:10])
    except ValueError:
        return None


def scan_archive(root: Path) -> tuple[list[dict], int]:
    """扫描 spec/archive/ → 合成运行记录列表与归档计数。"""
    archive = root / "spec" / "archive"
    if not archive.is_dir():
        print(f"错误: 归档目录不存在: {archive}", file=sys.stderr)
        sys.exit(2)
    records: list[dict] = []
    skipped = 0
    for d in sorted(p for p in archive.iterdir() if p.is_dir()):
        m = ARCHIVE_DIR_DATE.match(d.name)
        if m:
            archived_day, name = parse_date(m.group(1)), m.group(2)
        else:
            archived_day, name = None, d.name
        meta = parse_spec_yaml(d / ".spec.yaml")
        created = parse_date(meta.get("created"))
        lead = None
        if archived_day and created:
            lead = (archived_day - created).days * 86400
        if meta.get("created") and lead is None:
            skipped += 1
        records.append({
            "run_id": d.name,
            "arm": "archive",
            "spec": name,
            "spec_type": spec_type(name),
            "lead_time_seconds": lead,
            "created": meta.get("created"),
            "archived_date": archived_day.isoformat() if archived_day else None,
            "title": meta.get("title"),
        })
    if not records:
        print(f"错误: 归档目录为空（无有效归档）: {archive}", file=sys.stderr)
        sys.exit(2)
    if skipped:
        print(f"提示: {skipped} 条归档缺 .spec.yaml created，"
              f"lead_time 不计入分布（D2 null 纪律）", file=sys.stderr)
    return records, len(records)


def collect_alert_stats(path: Path):
    """读 admin_alerts.json → ({spec: 告警数}, 停滞告警总数)；文件缺失 → (None, 0)。"""
    if not path.is_file():
        return None, 0
    data = json.loads(path.read_text(encoding="utf-8"))
    per_spec: dict[str, int] = {}
    stalls = 0
    for a in data:
        if not isinstance(a, dict):
            continue
        spec = a.get("spec")
        if spec:
            per_spec[str(spec)] = per_spec.get(str(spec), 0) + 1
        if a.get("signal_type") == STALL_SIGNAL:
            stalls += 1
    return per_spec, stalls


def render_report(metrics: dict, root: Path, archive_count: int) -> str:
    """渲染 Markdown 报告（字段覆盖率表 + 结果层字段表）。"""
    ol = metrics["outcome_layer"]
    cov = ol.get("coverage", {})
    g = metrics["guardrails"]
    lines: list[str] = []
    lines.append("# 归档回填报告：metrics v3 结果层基线\n")
    lines.append(f"- fenixd 检出：`{root}`（只读扫描）")
    lines.append(f"- 归档 SPEC 数（archive_count）：**{archive_count}**")
    lines.append(f"- schema：metrics v{metrics.get('schema_version', '3.0')}")
    lines.append("- null 纪律（D2）：字段不可得输出 null（报告渲染为「—」），"
                 "绝不 0 伪装；护栏字段 0.0 仅限检查机制在场且确认零事件\n")

    lines.append("## 字段覆盖率表\n")
    lines.append("| 字段 | 覆盖率（有值条目/候选条目） |")
    lines.append("|---|---|")
    for k in sorted(cov):
        lines.append(f"| `{k}` | {cov[k]} |")
    lines.append("")

    lines.append("## 结果层字段（outcome_layer，跨来源汇总）\n")
    lines.append("| 字段 | 值 |")
    lines.append("|---|---|")
    overall = ol.get("archive", {})
    for k in ("lead_time", "rework_rate", "defect_ratio", "innovation_ratio",
              "autonomous_completion_rate", "flow_time_active", "flow_time_wait",
              "flow_efficiency"):
        v = overall.get(k)
        lines.append(f"| `{k}` | {json.dumps(v, ensure_ascii=False) if v is not None else '—'} |")
    lines.append(f"| `flow_wip` | {ol.get('flow_wip') if ol.get('flow_wip') is not None else '—'} |")
    fd = ol.get("flow_distribution")
    lines.append(f"| `flow_distribution` | "
                 f"{json.dumps(fd, ensure_ascii=False) if fd else '—'} |\n")

    lines.append("## 交接质量四代理（设计稿 §2.6.4）\n")
    lines.append("| 代理 | 值 | 覆盖 |")
    lines.append("|---|---|---|")
    hcov = ol.get("handoff_coverage", {})
    for k in ("handoff_actionability", "handoff_fidelity", "handoff_clarity",
              "handoff_efficiency", "handoff_stall_density", "handoff_overall"):
        v = ol.get(k)
        c = hcov.get(k, "—")
        lines.append(f"| `{k}` | {v if v is not None else '—'} | {c} |")
    lines.append("")

    lines.append("## 护栏（越线即拒）\n")
    lines.append("| 字段 | 值 | 机制在场占比 |")
    lines.append("|---|---|---|")
    gcov = g.get("coverage", {})
    for k in ("pseudo_fix_rate", "misfix_rate"):
        v = g.get(k)
        lines.append(f"| `{k}` | {v if v is not None else '—'} | {gcov.get(k, '—')} |")
    lines.append("")

    lines.append("## 产品层 / 诊断层\n")
    lines.append("schema 占位、值恒 null（design D5）：产品层 ← L2 隐藏测试与"
                 "静态分析（设计稿 §13.2 #07/#08），诊断层 ← "
                 "add-diagnostics-aggregation（§13.2 #12），由后续 SPEC 接通。\n")

    lines.append("## 归档明细（类型 × lead_time 天）\n")
    lines.append("| 归档 | 类型 | created | 归档日 | lead_time（天） |")
    lines.append("|---|---|---|---|---|")
    for r in metrics.get("archive_records", []):
        lt = r.get("lead_time_seconds")
        lines.append(
            f"| {r['run_id']} | {r['spec_type']} | {r.get('created') or '—'} | "
            f"{r.get('archived_date') or '—'} | "
            f"{lt // 86400 if lt is not None else '—'} |")
    lines.append("")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="归档回填（fenixd 检出 spec/archive/ → v3 结果层基线，只读）")
    ap.add_argument("--fenixd-root", required=True, help="fenix-harness 检出根（只读）")
    ap.add_argument("--out-dir", default=None,
                    help="输出目录（默认 evaluation/reports/archive_backfill）")
    args = ap.parse_args(argv)

    root = Path(args.fenixd_root)
    if not root.is_dir():
        print(f"错误: fenixd 根目录不存在: {root}", file=sys.stderr)
        return 2

    records, archive_count = scan_archive(root)
    state_path = root / ".fenix" / "STATE.md"
    state_specs = parse_state(state_path) if state_path.is_file() else []
    alerts, stalls = collect_alert_stats(root / ".fenix" / "admin_alerts.json")

    metrics = v3_sections(records=records, state_specs=state_specs, alerts=None)
    # 停滞事件密度（回填口径）：停滞告警数 / 在飞 implementer run 数
    impl_runs = metrics["outcome_layer"].get("handoff_denominators", {}).get(
        "implementer_runs", 0)
    metrics["outcome_layer"]["handoff_stall_density"] = (
        round(stalls / impl_runs, 4) if impl_runs and stalls else None)
    metrics["archive_count"] = archive_count
    metrics["fenixd_root"] = str(root)
    metrics["state_specs_n"] = len(state_specs)
    metrics["alert_specs_n"] = len(alerts or {})
    metrics["archive_records"] = records

    eval_root = Path(__file__).resolve().parent
    out_dir = (Path(args.out_dir) if args.out_dir
               else eval_root / "reports" / "archive_backfill")
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "archive_backfill_metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "archive_backfill_report.md").write_text(
        render_report(metrics, root, archive_count), encoding="utf-8")
    print(json.dumps({
        "archive_count": archive_count,
        "state_specs": len(state_specs),
        "out_dir": str(out_dir),
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
