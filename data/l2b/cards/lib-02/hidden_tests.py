#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""lib-02 隐藏功能测试（L2B 卡数据件）。

用法：python3 hidden_tests.py（cwd = 被测工作区根）；退出码 0 全过 / 1 有失败。
SUMMARY 行供 l2b_validate.py 解析；每个 check(...) 行以 `# covers: REQ-x`
注解对应需求（覆盖对账依据）。
"""
from __future__ import annotations

import sys

from semver import compare_versions, parse_version

CASES = []


def check(name, req, fn):
    try:
        fn()
        CASES.append((name, req, True, ""))
    except Exception as e:  # 测试收集器须吞住任意断言异常再统一上报
        CASES.append((name, req, False, f"{type(e).__name__}: {e}"))




def t_parse_shapes():
    assert parse_version("1.2.3") == (1, 2, 3)
    assert parse_version("v2.0.1") == (2, 0, 1)
    assert parse_version("V3.1.0") == (3, 1, 0)
    assert parse_version("1.2") == (1, 2, 0)


def t_invalid_inputs():
    for bad in ("1", "1.2.3.4", "x.y.z", "1.-2.3", " 1.2.3 extra", "1.2.x", ""):
        try:
            parse_version(bad)
        except ValueError as e:
            assert bad in str(e) or bad in repr(e), f"消息应含原文: {e}"
        else:
            raise AssertionError(f"应抛 ValueError: {bad!r}")


def t_compare():
    assert compare_versions("1.2.3", "1.2.3") == 0
    assert compare_versions("1.2.3", "1.10.0") == -1
    assert compare_versions("2.0.0", "1.9.9") == 1
    assert compare_versions("1.2", "1.2.0") == 0
    assert compare_versions("0.9.0", "1.0.0") == -1


def main():
    check("解析形态", "REQ-1", t_parse_shapes)  # covers: REQ-1
    check("非法输入", "REQ-2", t_invalid_inputs)  # covers: REQ-2
    check("比较口径", "REQ-3", t_compare)  # covers: REQ-3
    passed = sum(1 for _, _, ok, _ in CASES if ok)
    failed = len(CASES) - passed
    for name, req, ok, msg in CASES:
        print(("PASS" if ok else "FAIL"), req, name, msg)
    print(f"SUMMARY passed={passed} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
