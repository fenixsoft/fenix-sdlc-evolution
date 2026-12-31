#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""lib-03 隐藏功能测试（L2B 卡数据件）。

用法：python3 hidden_tests.py（cwd = 被测工作区根）；退出码 0 全过 / 1 有失败。
SUMMARY 行供 l2b_validate.py 解析；每个 check(...) 行以 `# covers: REQ-x`
注解对应需求（覆盖对账依据）。
"""
from __future__ import annotations

import sys

from ratelimit import TokenBucket

CASES = []


def check(name, req, fn):
    try:
        fn()
        CASES.append((name, req, True, ""))
    except Exception as e:  # 测试收集器须吞住任意断言异常再统一上报
        CASES.append((name, req, False, f"{type(e).__name__}: {e}"))


class FakeClock:
    """可推进的虚拟时钟（秒）。"""

    def __init__(self, now=0.0):
        self.now = float(now)
        self.sleeps = []

    def time(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += float(seconds)

    def advance(self, seconds):
        self.now += float(seconds)


def t_full_bucket_capacity():
    clock = FakeClock()
    bucket = TokenBucket(3, 1.0, clock=clock.time, sleep=clock.sleep)
    assert bucket.try_consume() is True
    assert bucket.try_consume() is True
    assert bucket.try_consume() is True
    assert bucket.try_consume() is False


def t_all_or_nothing():
    clock = FakeClock()
    bucket = TokenBucket(1.5, 0.0, clock=clock.time, sleep=clock.sleep)
    assert bucket.try_consume(1) is True
    before = bucket.available()
    assert bucket.try_consume(1) is False
    assert bucket.available() == before


def t_refill_and_cap():
    clock = FakeClock()
    bucket = TokenBucket(2.0, 1.0, clock=clock.time, sleep=clock.sleep)
    bucket.try_consume(2)
    assert bucket.available() == 0
    clock.advance(1.0)
    assert abs(bucket.available() - 1.0) < 1e-9
    clock.advance(10.0)
    assert bucket.available() == 2.0


def t_wait_consume_uses_injected_sleep():
    clock = FakeClock()
    bucket = TokenBucket(1.0, 2.0, clock=clock.time, sleep=clock.sleep)
    bucket.try_consume(1)
    bucket.wait_consume(1)
    assert clock.sleeps, "应经注入 sleep 等待"
    assert bucket.available() >= 0 and bucket.try_consume() is False


def t_available_consistent():
    clock = FakeClock()
    bucket = TokenBucket(5.0, 0.0, clock=clock.time, sleep=clock.sleep)
    bucket.try_consume(2)
    assert bucket.available() == 3.0


def t_fractional_accumulation():
    clock = FakeClock()
    bucket = TokenBucket(10.0, 0.5, clock=clock.time, sleep=clock.sleep)
    bucket.try_consume(10)
    clock.advance(1.0)
    assert bucket.try_consume(1) is False
    clock.advance(1.0)
    assert bucket.try_consume(1) is True


def main():
    check("满桶容量", "REQ-1", t_full_bucket_capacity)  # covers: REQ-1
    check("整笔消费", "REQ-2", t_all_or_nothing)  # covers: REQ-2
    check("回填与封顶", "REQ-3", t_refill_and_cap)  # covers: REQ-3
    check("等待扣减", "REQ-4", t_wait_consume_uses_injected_sleep)  # covers: REQ-4
    check("可用量一致", "REQ-5", t_available_consistent)  # covers: REQ-5
    check("小数累积", "REQ-6", t_fractional_accumulation)  # covers: REQ-6
    passed = sum(1 for _, _, ok, _ in CASES if ok)
    failed = len(CASES) - passed
    for name, req, ok, msg in CASES:
        print(("PASS" if ok else "FAIL"), req, name, msg)
    print(f"SUMMARY passed={passed} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
