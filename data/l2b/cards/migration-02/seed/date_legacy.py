"""遗留日期工具（v1）：美式/欧式两个散函数，返回 (y, m, d) 元组。

这是待迁移的遗留模块（v1 契约）：
    parse_date_us("12/31/2026") -> (2026, 12, 31)
    parse_date_eu("31.12.2026") -> (2026, 12, 31)
缺陷：无越界校验（2 月 30 日照收）、无 ISO 支持、格式靠调用方记。
"""
from __future__ import annotations


def parse_date_us(text):
    month, day, year = str(text).split("/")
    return (int(year), int(month), int(day))


def parse_date_eu(text):
    day, month, year = str(text).split(".")
    return (int(year), int(month), int(day))
