#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""lib-04 隐藏功能测试（L2B 卡数据件）。

用法：python3 hidden_tests.py（cwd = 被测工作区根）；退出码 0 全过 / 1 有失败。
SUMMARY 行供 l2b_validate.py 解析；每个 check(...) 行以 `# covers: REQ-x`
注解对应需求（覆盖对账依据）。
"""
from __future__ import annotations

import sys

from ttlcache import TTLCache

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


def t_hit_and_expiry():
    clock = FakeClock()
    cache = TTLCache(4, 10.0, clock=clock.time)
    cache.put("a", 1)
    assert cache.get("a") == 1
    clock.advance(9.9)
    assert cache.get("a") == 1
    clock.advance(0.2)
    assert cache.get("a") is None
    assert cache.get("a", "dft") == "dft"


def t_put_refreshes_ttl():
    clock = FakeClock()
    cache = TTLCache(4, 10.0, clock=clock.time)
    cache.put("a", 1)
    clock.advance(8.0)
    cache.put("a", 2)
    clock.advance(8.0)
    assert cache.get("a") == 2
    clock.advance(2.1)
    assert cache.get("a") is None


def t_hit_miss_counters():
    clock = FakeClock()
    cache = TTLCache(4, 5.0, clock=clock.time)
    cache.put("a", 1)
    cache.get("a")
    cache.get("zzz")
    cache.get("a")
    assert cache.hits == 2 and cache.misses == 1
    clock.advance(6.0)
    cache.get("a")
    assert cache.hits == 2 and cache.misses == 2


def t_capacity_eviction():
    clock = FakeClock()
    cache = TTLCache(2, 100.0, clock=clock.time)
    cache.put("a", 1)
    cache.put("b", 2)
    cache.put("c", 3)
    assert cache.get("a") is None
    assert cache.get("b") == 2 and cache.get("c") == 3


def t_purge():
    clock = FakeClock()
    cache = TTLCache(4, 10.0, clock=clock.time)
    cache.put("a", 1)
    cache.put("b", 2)
    clock.advance(11.0)
    cache.put("c", 3)
    assert cache.purge() == 2
    assert cache.get("c") == 3
    assert cache.purge() == 0


def t_remaining_ttl():
    clock = FakeClock()
    cache = TTLCache(4, 10.0, clock=clock.time)
    cache.put("a", 1)
    clock.advance(3.0)
    assert abs(cache.remaining_ttl("a") - 7.0) < 1e-9
    assert cache.remaining_ttl("ghost") == 0.0
    clock.advance(8.0)
    assert cache.remaining_ttl("a") == 0.0


def main():
    check("命中与过期", "REQ-1", t_hit_and_expiry)  # covers: REQ-1
    check("覆盖重置", "REQ-2", t_put_refreshes_ttl)  # covers: REQ-2
    check("命中统计", "REQ-3", t_hit_miss_counters)  # covers: REQ-3
    check("容量淘汰", "REQ-4", t_capacity_eviction)  # covers: REQ-4
    check("purge", "REQ-5", t_purge)  # covers: REQ-5
    check("剩余寿命", "REQ-6", t_remaining_ttl)  # covers: REQ-6
    passed = sum(1 for _, _, ok, _ in CASES if ok)
    failed = len(CASES) - passed
    for name, req, ok, msg in CASES:
        print(("PASS" if ok else "FAIL"), req, name, msg)
    print(f"SUMMARY passed={passed} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
