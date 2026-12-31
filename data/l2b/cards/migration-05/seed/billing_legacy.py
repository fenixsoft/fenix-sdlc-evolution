"""遗留计费引擎（v1）：单文件巨函数，阶梯/折扣/税/封顶糊在一起。

这是待迁移的遗留模块（v1 契约）：
    flat_calculate(items, rate_table, tax_rate, discount_rate, cap_monthly)
已知缺陷：无审计、无幂等、无多币种、舍入口径漂移、巨函数无法单测。
（本文件为迁移输入资产，允许长函数；v2 交付须满足 spec 的 NFR 口径。）
"""
from __future__ import annotations


def flat_calculate(items, rate_table, tax_rate=0.0, discount_rate=1.0, cap_monthly=None):
    subtotal = 0
    for item in items:
        name = item["name"]
        units = item["units"]
        tiers = rate_table[name]
        remaining = units
        amount = 0
        idx = 0
        while remaining > 0 and idx < len(tiers):
            cap, price = tiers[idx]
            take = remaining if cap is None else min(remaining, cap)
            amount += take * price
            remaining -= take
            idx += 1
        subtotal += amount
    subtotal = int(subtotal * discount_rate + 0.5)
    subtotal = int(subtotal * (1 + tax_rate) + 0.5)
    if cap_monthly is not None and subtotal > cap_monthly:
        subtotal = cap_monthly
    return subtotal
