#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""migration-02 隐藏功能测试（L2B 卡数据件）。

用法：python3 hidden_tests.py（cwd = 被测工作区根）；退出码 0 全过 / 1 有失败。
SUMMARY 行供 l2b_validate.py 解析；每个 check(...) 行以 `# covers: REQ-x`
注解对应需求（覆盖对账依据）。
"""
from __future__ import annotations

import sys

import datetime
from dates import format_iso, parse_any

CASES = []


def check(name, req, fn):
    try:
        fn()
        CASES.append((name, req, True, ""))
    except Exception as e:  # 测试收集器须吞住任意断言异常再统一上报
        CASES.append((name, req, False, f"{type(e).__name__}: {e}"))




def _expect_unparseable(fn, text):
    try:
        fn(text)
    except ValueError as e:
        assert str(e).startswith("unparseable:") and text in str(e), e
        return
    raise AssertionError(f"应抛 unparseable: {text!r}")


def t_routing():
    assert parse_any("2026-01-02") == datetime.date(2026, 1, 2)
    assert parse_any("1/15/2026") == datetime.date(2026, 1, 15)
    assert parse_any("15.1.2026") == datetime.date(2026, 1, 15)
    assert parse_any("12/31/2026") == datetime.date(2026, 12, 31)


def t_bounds_and_malformed():
    _expect_unparseable(parse_any, "2026-13-01")
    _expect_unparseable(parse_any, "2/30/2026")
    _expect_unparseable(parse_any, "30.2.2026")
    _expect_unparseable(parse_any, "1/2")
    _expect_unparseable(parse_any, "")
    _expect_unparseable(parse_any, "not a date")


def t_iso_roundtrip():
    d = datetime.date(2026, 1, 5)
    assert format_iso(d) == "2026-01-05"
    assert format_iso(datetime.date(999, 12, 1)) == "0999-12-01"
    for day in (datetime.date(2026, 1, 2), datetime.date(2024, 2, 29)):
        assert parse_any(format_iso(day)) == day


def main():
    check("分隔符路由", "REQ-1", t_routing)  # covers: REQ-1
    check("越界与畸形", "REQ-2", t_bounds_and_malformed)  # covers: REQ-2
    check("ISO 补零往返", "REQ-3", t_iso_roundtrip)  # covers: REQ-3
    passed = sum(1 for _, _, ok, _ in CASES if ok)
    failed = len(CASES) - passed
    for name, req, ok, msg in CASES:
        print(("PASS" if ok else "FAIL"), req, name, msg)
    print(f"SUMMARY passed={passed} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
