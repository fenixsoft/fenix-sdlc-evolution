#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""migration-03 隐藏功能测试（L2B 卡数据件）。

用法：python3 hidden_tests.py（cwd = 被测工作区根）；退出码 0 全过 / 1 有失败。
SUMMARY 行供 l2b_validate.py 解析；每个 check(...) 行以 `# covers: REQ-x`
注解对应需求（覆盖对账依据）。
"""
from __future__ import annotations

import sys

from report import Exporter

CASES = []


def check(name, req, fn):
    try:
        fn()
        CASES.append((name, req, True, ""))
    except Exception as e:  # 测试收集器须吞住任意断言异常再统一上报
        CASES.append((name, req, False, f"{type(e).__name__}: {e}"))




HEADERS = {"name": "客户", "city": "城市", "amount": "金额"}


def t_column_mapping():
    rows = [{"name": "甲", "amount": 100}, {"city": "杭州", "amount": 250}]
    csv_text, errors = Exporter(HEADERS, price_cols=("amount",)).export(rows)
    lines = csv_text.splitlines()
    assert lines[0] == "客户,城市,金额"
    assert lines[1] == "甲,,¥1.00"
    assert lines[2] == ",杭州,¥2.50"
    assert errors == []


def t_rfc4180_escape():
    rows = [{"name": '张,三', "city": "a\"b", "amount": 1},
            {"name": "多\n行", "city": "x", "amount": 2}]
    csv_text, _errors = Exporter(HEADERS, price_cols=("amount",)).export(rows)
    assert '"张,三"' in csv_text
    assert '"a""b"' in csv_text
    assert '"多\n行"' in csv_text
    clean = Exporter({"a": "A"}).export([{"a": "plain"}])[0]
    assert "plain" in clean.splitlines()[1] and '"' not in clean.splitlines()[1]


def t_price_format_and_errors():
    rows = [{"name": "甲", "amount": 1234},
            {"name": "乙", "amount": -500},
            {"name": "丙", "amount": "bad"},
            {"name": "丁", "amount": True}]
    csv_text, errors = Exporter(HEADERS, price_cols=("amount",)).export(rows)
    lines = csv_text.splitlines()
    assert "¥12.34" in lines[1] and "-¥5.00" in lines[2]
    assert lines[3].split(",")[2] == "" and lines[4].split(",")[2] == ""
    assert errors == [
        {"row": 3, "key": "amount", "value": "bad"},
        {"row": 4, "key": "amount", "value": True},
    ]


def t_summary_row():
    rows = [{"name": "a", "amount": 100}, {"name": "b", "amount": 250}]
    csv_text, _ = Exporter(HEADERS, price_cols=("amount",), summary_label="TOTAL").export(rows)
    last = csv_text.splitlines()[-1]
    assert last.startswith("TOTAL,")
    assert "¥3.50" in last


def t_error_row_numbering():
    rows = [{"name": "a", "amount": 1},
            {"name": "b", "amount": "x"},
            {"name": "c", "amount": "y"}]
    _csv_text, errors = Exporter(HEADERS, price_cols=("amount",)).export(rows)
    assert [e["row"] for e in errors] == [2, 3]
    assert [e["key"] for e in errors] == ["amount", "amount"]


def t_empty_input():
    csv_text, errors = Exporter(HEADERS, price_cols=("amount",)).export([])
    lines = csv_text.splitlines()
    assert len(lines) == 2 and lines[0] == "客户,城市,金额"
    assert "¥0.00" in lines[1] and lines[1].startswith("合计,")
    assert errors == []


def main():
    check("列映射", "REQ-1", t_column_mapping)  # covers: REQ-1
    check("RFC4180 转义", "REQ-2", t_rfc4180_escape)  # covers: REQ-2
    check("货币与错误", "REQ-3", t_price_format_and_errors)  # covers: REQ-3
    check("汇总行", "REQ-4", t_summary_row)  # covers: REQ-4
    check("行号口径", "REQ-5", t_error_row_numbering)  # covers: REQ-5
    check("空输入", "REQ-6", t_empty_input)  # covers: REQ-6
    passed = sum(1 for _, _, ok, _ in CASES if ok)
    failed = len(CASES) - passed
    for name, req, ok, msg in CASES:
        print(("PASS" if ok else "FAIL"), req, name, msg)
    print(f"SUMMARY passed={passed} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
