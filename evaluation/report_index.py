#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""report_index.py — 跨批评测报告索引页生成器。

SPEC: add-eval-observability-report。

扫描 ``--reports-dir``（缺省 evaluation/reports/）下全部批次目录（判据：目录
内含 metrics.json 或 report.html），生成跨批索引 ``index.html``：每批一行，
含批次名、日期、臂数、格数与 report.html 链接（纯 HTML+CSS，零 JS 动画，
与 report_html 同一静态纪律）。

每行字段：
  批次    目录名（链接到该批 report.html，缺报告时无链接）
  日期    批内 summary.json finished_at → metrics.json mtime → 「—」
  臂数    metrics.json spec_level 键数（缺 metrics → 「—」）
  格数    runs/*.json 的 unique spec 数（runs 缺失 → 「—」）

口径纪律：缺口显「—」不显 0；数值 tabular-nums。

退出码：0 索引生成（含零批次的空索引）· 2 reports 目录不存在。
"""
from __future__ import annotations

import argparse
import html
import json
import sys
import time
from pathlib import Path

EVAL_ROOT = Path(__file__).resolve().parent
EM_DASH = "—"

CSS = """\
body { margin:0; padding:24px; background:#f8fafc; color:#1a1f2e;
       font:14px/1.5 "Segoe UI","Microsoft YaHei",sans-serif;
       font-variant-numeric:tabular-nums; }
h1 { font-size:18px; margin:0 0 12px; }
table.grid { width:100%; border-collapse:collapse; font-size:13px; background:#fff; }
table.grid th, table.grid td { border:1px solid #e5e7eb; padding:6px 10px; text-align:left; }
table.grid thead th { background:#eef2f7; }
table.grid tbody tr:nth-child(even) { background:#f8fafc; }
td.num, th.num { text-align:right; }
a { color:#1d4ed8; text-decoration:none; }
.mut { color:#6b7280; }
.note { color:#6b7280; font-size:12px; margin-top:10px; }
"""


def esc(v) -> str:
    return html.escape(str(v))


def batch_date(batch_dir: Path) -> str:
    """日期口径：summary.finished_at → metrics.json mtime → 「—」。"""
    summary = batch_dir / "summary.json"
    if summary.is_file():
        try:
            d = json.loads(summary.read_text(encoding="utf-8"))
            if isinstance(d, dict) and d.get("finished_at"):
                return str(d["finished_at"])
        except (OSError, json.JSONDecodeError):
            pass
    metrics = batch_dir / "metrics.json"
    if metrics.is_file():
        try:
            return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(metrics.stat().st_mtime))
        except OSError:
            pass
    return EM_DASH


def arm_count(batch_dir: Path) -> str:
    metrics = batch_dir / "metrics.json"
    if not metrics.is_file():
        return EM_DASH
    try:
        d = json.loads(metrics.read_text(encoding="utf-8"))
        sl = d.get("spec_level")
        if isinstance(sl, dict) and sl:
            return str(len(sl))
    except (OSError, json.JSONDecodeError):
        pass
    return EM_DASH


def cell_count(batch_dir: Path) -> str:
    runs = batch_dir / "runs"
    if not runs.is_dir():
        return EM_DASH
    cells = set()
    for p in runs.glob("*.json"):
        if ".rejudge." in p.name:
            continue
        try:
            r = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(r, dict):
                cells.add(str(r.get("spec") or r.get("instance_id") or ""))
        except (OSError, json.JSONDecodeError):
            continue
    cells.discard("")
    return str(len(cells)) if cells else EM_DASH


def discover_batches(reports_dir: Path) -> list:
    """批次目录 = reports/ 下含 metrics.json 或 report.html 的子目录（名字排序）。"""
    out = []
    for p in sorted(reports_dir.iterdir()):
        if p.is_dir() and ((p / "metrics.json").is_file() or (p / "report.html").is_file()):
            out.append(p)
    return out


def render(batches: list) -> str:
    rows = []
    for d in batches:
        report = d / "report.html"
        name = f'<a href="{esc(d.name)}/report.html">{esc(d.name)}</a>' if report.is_file() \
            else f'<span class="mut">{esc(d.name)}</span>'
        rows.append(f'<tr data-batch-row="{esc(d.name)}"><td>{name}</td>'
                    f'<td>{esc(batch_date(d))}</td>'
                    f'<td class="num">{esc(arm_count(d))}</td>'
                    f'<td class="num">{esc(cell_count(d))}</td></tr>')
    body = "".join(rows) or f'<tr><td colspan="4">{EM_DASH}</td></tr>'
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>评测观测报告索引</title>
<style>{CSS}</style>
</head>
<body>
<h1>评测观测报告索引</h1>
<table class="grid" id="batch-index">
<thead><tr><th>批次</th><th>日期</th><th class="num">臂数</th><th class="num">格数</th></tr></thead>
<tbody>{body}</tbody>
</table>
<p class="note" data-field="batch-count">{len(batches)} 个批次 · 纯静态 HTML（零 JS 动画）</p>
</body>
</html>"""


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="跨批评测报告索引页生成器（纯 HTML+CSS，零 JS）")
    ap.add_argument("--reports-dir", default=str(EVAL_ROOT / "reports"),
                    help="批次报告根目录（缺省 evaluation/reports/）")
    ap.add_argument("--out", help="index.html 输出路径（缺省 <reports-dir>/index.html）")
    args = ap.parse_args(argv)
    reports_dir = Path(args.reports_dir)
    if not reports_dir.is_dir():
        print(f"错误: reports 目录不存在: {reports_dir}", file=sys.stderr)
        return 2
    out = Path(args.out) if args.out else reports_dir / "index.html"
    batches = discover_batches(reports_dir)
    out.write_text(render(batches), encoding="utf-8")
    print(json.dumps({"out": str(out), "batches": len(batches),
                      "names": [d.name for d in batches]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
