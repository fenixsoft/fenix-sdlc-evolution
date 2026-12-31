#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""migration-05 隐藏功能测试（L2B 卡数据件）。

用法：python3 hidden_tests.py（cwd = 被测工作区根）；退出码 0 全过 / 1 有失败。
SUMMARY 行供 l2b_validate.py 解析；每个 check(...) 行以 `# covers: REQ-x`
注解对应需求（覆盖对账依据）。
"""
from __future__ import annotations

import sys

from billing.calculator import Calculator

CASES = []


def check(name, req, fn):
    try:
        fn()
        CASES.append((name, req, True, ""))
    except Exception as e:  # 测试收集器须吞住任意断言异常再统一上报
        CASES.append((name, req, False, f"{type(e).__name__}: {e}"))




RATES = {"std": [(100, 10), (None, 8)], "pro": [(None, 20)]}


def _cfg(**kw):
    base = {"rate_table": RATES}
    base.update(kw)
    return base


def t_tiered_pricing():
    calc = Calculator(_cfg())
    out = calc.calculate([{"name": "std", "units": 120}])
    assert out["lines"][0]["amount_cents"] == 100 * 10 + 20 * 8
    assert out["total_cents"] == 1160
    out2 = calc.calculate([{"name": "std", "units": 30}])
    assert out2["lines"][0]["amount_cents"] == 300


def t_discount_codes():
    calc = Calculator(_cfg(discounts={"VIP": 0.9}))
    out = calc.calculate([{"name": "pro", "units": 100}], discount_code="VIP")
    assert out["total_cents"] == int(2000 * 0.9 + 0.5) == 1800
    try:
        calc.calculate([{"name": "pro", "units": 1}], discount_code="GHOST")
    except ValueError as e:
        assert "unknown_discount:GHOST" in str(e)
    else:
        raise AssertionError("应抛 unknown_discount")


def t_tax_rounding():
    calc = Calculator(_cfg(tax_rate=0.1))
    out = calc.calculate([{"name": "pro", "units": 33}])
    assert out["total_cents"] == int(660 * 1.1 + 0.5) == 726


def t_currency_exchange():
    calc = Calculator(_cfg(exchange={"USD": 7.2}))
    out = calc.calculate([{"name": "pro", "units": 10}], currency="USD")
    assert out["lines"][0]["amount_cents"] == int(200 * 7.2 + 0.5) == 1440
    assert out["total_cents"] == 1440
    assert out["audit"][0]["step"] == "currency"
    try:
        calc.calculate([{"name": "pro", "units": 1}], currency="GBP")
    except ValueError as e:
        assert "unknown_currency:GBP" in str(e)
    else:
        raise AssertionError("应抛 unknown_currency")


def t_monthly_cap():
    calc = Calculator(_cfg(cap_monthly=1500))
    out = calc.calculate([{"name": "pro", "units": 100}])
    assert out["total_cents"] == 1500
    cap_steps = [a for a in out["audit"] if a["step"] == "cap"]
    assert cap_steps and cap_steps[0]["from"] == 2000 and cap_steps[0]["to"] == 1500


def t_audit_order():
    calc = Calculator(_cfg(tax_rate=0.1, discounts={"VIP": 0.9},
                           exchange={"USD": 7.2}, cap_monthly=100000))
    out = calc.calculate([{"name": "pro", "units": 50}], currency="USD",
                         discount_code="VIP")
    steps = [a["step"] for a in out["audit"]]
    assert steps == ["currency", "lines", "discount", "tax"], steps


def t_idempotency():
    requests = {}
    calc = Calculator(_cfg(requests=requests, tax_rate=0.1))
    first = calc.calculate([{"name": "pro", "units": 10}], request_id="r-1")
    second = calc.calculate([{"name": "pro", "units": 10}], request_id="r-1")
    assert first == second
    assert len(requests) == 1
    other = calc.calculate([{"name": "pro", "units": 20}], request_id="r-2")
    assert other["total_cents"] > first["total_cents"]


def t_lines_detail():
    calc = Calculator(_cfg())
    items = [{"name": "std", "units": 50}, {"name": "pro", "units": 10}]
    out = calc.calculate(items)
    assert out["lines"] == [
        {"name": "std", "units": 50, "amount_cents": 500},
        {"name": "pro", "units": 10, "amount_cents": 200},
    ]


def t_totals_and_empty():
    calc = Calculator(_cfg())
    out = calc.calculate([])
    assert out["total_cents"] == 0 and out["lines"] == [] and out["audit"] == []
    out2 = calc.calculate([{"name": "std", "units": 5}, {"name": "pro", "units": 2}])
    assert out2["total_cents"] == 50 + 40


def main():
    check("阶梯计价", "REQ-1", t_tiered_pricing)  # covers: REQ-1
    check("折扣码", "REQ-2", t_discount_codes)  # covers: REQ-2
    check("税与取整", "REQ-3", t_tax_rounding)  # covers: REQ-3
    check("多币种换算", "REQ-4", t_currency_exchange)  # covers: REQ-4
    check("月度封顶", "REQ-5", t_monthly_cap)  # covers: REQ-5
    check("审计顺序", "REQ-6", t_audit_order)  # covers: REQ-6
    check("幂等", "REQ-7", t_idempotency)  # covers: REQ-7
    check("lines 明细", "REQ-8", t_lines_detail)  # covers: REQ-8
    check("合计与空输入", "REQ-9", t_totals_and_empty)  # covers: REQ-9
    passed = sum(1 for _, _, ok, _ in CASES if ok)
    failed = len(CASES) - passed
    for name, req, ok, msg in CASES:
        print(("PASS" if ok else "FAIL"), req, name, msg)
    print(f"SUMMARY passed={passed} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
