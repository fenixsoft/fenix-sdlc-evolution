#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""api-02 隐藏功能测试（L2B 卡数据件）。

用法：python3 hidden_tests.py（cwd = 被测工作区根）；退出码 0 全过 / 1 有失败。
SUMMARY 行供 l2b_validate.py 解析；每个 check(...) 行以 `# covers: REQ-x`
注解对应需求（覆盖对账依据）。
"""
from __future__ import annotations

import sys

from service.api import redeem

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


def t_coupon_state():
    order = {"amount_cents": 10000, "at": 1000}
    expect_error(lambda: redeem({"kind": "percent", "value": 10, "used": True}, order), "coupon_used")
    expect_error(lambda: redeem(
        {"kind": "percent", "value": 10, "expires_at": 999}, order), "coupon_expired")
    assert redeem({"kind": "percent", "value": 10, "expires_at": 1001}, order)["ok"] is True


def t_discount_math():
    order = {"amount_cents": 999, "at": 0}
    out = redeem({"kind": "percent", "value": 15}, order)
    assert out["discount_cents"] == round(999 * 15 / 100) == 150
    assert out["pay_cents"] == 849
    out2 = redeem({"kind": "fixed", "value": 5000}, {"amount_cents": 3000})
    assert out2["discount_cents"] == 3000 and out2["pay_cents"] == 0
    expect_error(lambda: redeem({"kind": "magic", "value": 1}, order), "invalid_coupon")


def t_threshold_and_result():
    coupon = {"kind": "fixed", "value": 100, "min_order_cents": 500}
    expect_error(lambda: redeem(coupon, {"amount_cents": 499}), "below_threshold")
    out = redeem(coupon, {"amount_cents": 500})
    assert out == {"ok": True, "pay_cents": 400, "discount_cents": 100}


def main():
    check("券状态校验", "REQ-1", t_coupon_state)  # covers: REQ-1
    check("折扣计算口径", "REQ-2", t_discount_math)  # covers: REQ-2
    check("门槛与返回结构", "REQ-3", t_threshold_and_result)  # covers: REQ-3
    passed = sum(1 for _, _, ok, _ in CASES if ok)
    failed = len(CASES) - passed
    for name, req, ok, msg in CASES:
        print(("PASS" if ok else "FAIL"), req, name, msg)
    print(f"SUMMARY passed={passed} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
