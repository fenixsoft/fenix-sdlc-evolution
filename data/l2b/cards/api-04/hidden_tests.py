#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""api-04 隐藏功能测试（L2B 卡数据件）。

用法：python3 hidden_tests.py（cwd = 被测工作区根）；退出码 0 全过 / 1 有失败。
SUMMARY 行供 l2b_validate.py 解析；每个 check(...) 行以 `# covers: REQ-x`
注解对应需求（覆盖对账依据）。
"""
from __future__ import annotations

import sys

from service.api import query_rows

CASES = []


def check(name, req, fn):
    try:
        fn()
        CASES.append((name, req, True, ""))
    except Exception as e:  # 测试收集器须吞住任意断言异常再统一上报
        CASES.append((name, req, False, f"{type(e).__name__}: {e}"))


from service.errors import ValidationError


def expect_error(fn, code):
    """断言 fn 抛出 ValidationError 且 code 匹配。"""
    try:
        fn()
    except ValidationError as e:
        assert e.code == code, f"期望 {code}，实际 {e.code}"
        return
    raise AssertionError(f"未抛 ValidationError({code})")


ROWS = [
    {"id": 1, "name": "a", "status": "open", "score": 3, "_internal": "x"},
    {"id": 2, "name": "b", "status": "done", "score": 1, "_internal": "y"},
    {"id": 3, "name": "c", "status": "open", "score": 2, "_internal": "z"},
]


def t_status_filter():
    out = query_rows(ROWS, {"status": "open"})
    assert out["total"] == 2 and [r["id"] for r in out["rows"]] == [1, 3]
    assert query_rows(ROWS, {})["total"] == 3


def t_sort():
    asc = query_rows(ROWS, {"sort": "score"})["rows"]
    assert [r["id"] for r in asc] == [2, 3, 1]
    desc = query_rows(ROWS, {"sort": "-score"})["rows"]
    assert [r["id"] for r in desc] == [1, 3, 2]
    keep = query_rows(ROWS, {})["rows"]
    assert [r["id"] for r in keep] == [1, 2, 3]


def t_paging():
    out = query_rows(ROWS, {"page": 2, "page_size": 2})
    assert [r["id"] for r in out["rows"]] == [3]
    assert out["total"] == 3 and out["pages"] == 2 and out["page"] == 2
    assert query_rows(ROWS, {"page": 9, "page_size": 2})["rows"] == []
    assert query_rows(ROWS, {"page": 0, "page_size": 2})["page"] == 1


def t_projection():
    out = query_rows(ROWS, {"fields": ["id", "name"]})
    assert all(set(r) == {"id", "name"} for r in out["rows"])
    plain = query_rows(ROWS, {})["rows"]
    assert all("_internal" not in r for r in plain)


def t_meta():
    out = query_rows([], {})
    assert out["total"] == 0 and out["pages"] == 0
    out2 = query_rows(ROWS, {"page_size": 2})
    assert out2["pages"] == 2 and out2["page_size"] == 2 and out2["page"] == 1


def t_page_size_guard():
    expect_error(lambda: query_rows(ROWS, {"page_size": 0}), "invalid_page_size")
    expect_error(lambda: query_rows(ROWS, {"page_size": 201}), "invalid_page_size")
    expect_error(lambda: query_rows(ROWS, {"page_size": "big"}), "invalid_page_size")
    assert query_rows(ROWS, {})["page_size"] == 20


def main():
    check("状态过滤", "REQ-1", t_status_filter)  # covers: REQ-1
    check("排序语法", "REQ-2", t_sort)  # covers: REQ-2
    check("分页切片", "REQ-3", t_paging)  # covers: REQ-3
    check("字段投影", "REQ-4", t_projection)  # covers: REQ-4
    check("元信息口径", "REQ-5", t_meta)  # covers: REQ-5
    check("page_size 防线", "REQ-6", t_page_size_guard)  # covers: REQ-6
    passed = sum(1 for _, _, ok, _ in CASES if ok)
    failed = len(CASES) - passed
    for name, req, ok, msg in CASES:
        print(("PASS" if ok else "FAIL"), req, name, msg)
    print(f"SUMMARY passed={passed} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
