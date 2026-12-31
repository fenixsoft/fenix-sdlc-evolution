#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""api-03 隐藏功能测试（L2B 卡数据件）。

用法：python3 hidden_tests.py（cwd = 被测工作区根）；退出码 0 全过 / 1 有失败。
SUMMARY 行供 l2b_validate.py 解析；每个 check(...) 行以 `# covers: REQ-x`
注解对应需求（覆盖对账依据）。
"""
from __future__ import annotations

import sys

from service.api import create_order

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


T0 = 1_800_000_000
INV = {"A": 10, "B": 5}
PRICE = {"A": 1000, "B": 2500}


def _payload(**kw):
    base = {
        "items": [{"sku": "A", "qty": 2}],
        "address": {"name": "张三", "phone": "13800000000", "street": "街 1 号", "city": "杭州"},
        "created_at": T0,
    }
    base.update(kw)
    return base


def t_required_fields():
    store = {"orders": {}}
    expect_error(lambda: create_order(_payload(items=[]), INV, PRICE, store), "missing_field:items")
    expect_error(lambda: create_order({**_payload(), "items": None}, INV, PRICE, store), "missing_field:items")
    bad_addr = _payload(address={"name": "x", "phone": "y", "street": "z"})
    expect_error(lambda: create_order(bad_addr, INV, PRICE, store), "missing_field:city")


def t_stock_and_price():
    store = {"orders": {}}
    expect_error(
        lambda: create_order(_payload(items=[{"sku": "A", "qty": 99}]), INV, PRICE, store),
        "out_of_stock:A")
    expect_error(
        lambda: create_order(_payload(items=[{"sku": "Z", "qty": 1}]), INV, PRICE, store),
        "unknown_sku:Z")


def t_amount_math():
    out = create_order(
        _payload(items=[{"sku": "A", "qty": 2}, {"sku": "B", "qty": 1}]), INV, PRICE, {"orders": {}})
    assert out["order"]["amount_cents"] == 2 * 1000 + 2500


def t_idempotency():
    store = {"orders": {}}
    p = _payload(idempotency_key="cli-123")
    first = create_order(p, INV, PRICE, store)
    second = create_order(p, INV, PRICE, store)
    assert first["order"] == second["order"]
    assert len(store["orders"]) == 1


def t_order_no_seq():
    store = {"orders": {}}
    o1 = create_order(_payload(), INV, PRICE, store)["order"]["order_no"]
    o2 = create_order(_payload(), INV, PRICE, store)["order"]["order_no"]
    assert o1.endswith("-0001") and o2.endswith("-0002")
    assert o1.startswith("SO-")
    import datetime
    day = datetime.datetime.fromtimestamp(T0, tz=datetime.timezone.utc).strftime("%Y%m%d")
    assert o1 == f"SO-{day}-0001"


def t_result_shape():
    out = create_order(_payload(), INV, PRICE, {"orders": {}})
    order = out["order"]
    assert set(order) == {"order_no", "items", "amount_cents", "address"}
    assert order["items"] == [{"sku": "A", "qty": 2, "price_cents": 1000}]
    assert set(order["address"]) == {"name", "phone", "street", "city"}


def main():
    check("必填项校验", "REQ-1", t_required_fields)  # covers: REQ-1
    check("库存与价格缺口", "REQ-2", t_stock_and_price)  # covers: REQ-2
    check("金额计算", "REQ-3", t_amount_math)  # covers: REQ-3
    check("幂等键", "REQ-4", t_idempotency)  # covers: REQ-4
    check("订单号序号", "REQ-5", t_order_no_seq)  # covers: REQ-5
    check("返回结构", "REQ-6", t_result_shape)  # covers: REQ-6
    passed = sum(1 for _, _, ok, _ in CASES if ok)
    failed = len(CASES) - passed
    for name, req, ok, msg in CASES:
        print(("PASS" if ok else "FAIL"), req, name, msg)
    print(f"SUMMARY passed={passed} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
