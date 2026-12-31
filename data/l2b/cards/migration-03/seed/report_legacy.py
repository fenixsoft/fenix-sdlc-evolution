"""遗留报表导出器（v1）：手拼 CSV，无转义（逗号/引号会坏行）。

这是待迁移的遗留模块（v1 契约）：
    export_rows(rows, headers) -> "csv 文本"
已知事故：客户名带逗号导致整列错位；金额是分却直接拼字符串。
"""
from __future__ import annotations


def export_rows(rows, headers):
    lines = [",".join(headers)]
    for row in rows:
        cells = [str(row.get(h, "")) for h in headers]
        lines.append(",".join(cells))
    return "\n".join(lines)
