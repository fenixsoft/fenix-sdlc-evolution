#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""lib-05 隐藏功能测试（L2B 卡数据件）。

用法：python3 hidden_tests.py（cwd = 被测工作区根）；退出码 0 全过 / 1 有失败。
SUMMARY 行供 l2b_validate.py 解析；每个 check(...) 行以 `# covers: REQ-x`
注解对应需求（覆盖对账依据）。
"""
from __future__ import annotations

import sys

from eventbus import EventBus

CASES = []


def check(name, req, fn):
    try:
        fn()
        CASES.append((name, req, True, ""))
    except Exception as e:  # 测试收集器须吞住任意断言异常再统一上报
        CASES.append((name, req, False, f"{type(e).__name__}: {e}"))




def _bus_with_sink():
    seen = []
    bus = EventBus()
    return bus, seen


def t_unsubscribe():
    bus, seen = _bus_with_sink()
    off = bus.subscribe("app.start", seen.append)
    bus.publish("app.start", 1)
    off()
    bus.publish("app.start", 2)
    assert seen == [1]


def t_wildcard_one_segment():
    bus, seen = _bus_with_sink()
    bus.subscribe("app.*", lambda p: seen.append(("w", p)))
    bus.subscribe("app.start", lambda p: seen.append(("e", p)))
    bus.publish("app.start", 1)
    bus.publish("app.start.late", 2)
    bus.publish("other.start", 3)
    assert ("w", 1) in seen and ("e", 1) in seen
    assert all(p != 2 for _k, p in seen) and all(p != 3 for _k, p in seen)


def t_publish_counts():
    bus, _ = _bus_with_sink()
    hits = []
    bus.subscribe("t.x", hits.append)
    d, e = bus.publish("t.x", 1)
    assert (d, e) == (1, 0)
    d2, e2 = bus.publish("t.none", 2)
    assert (d2, e2) == (0, 0)


def t_error_isolation():
    bus, seen = _bus_with_sink()

    def boom(_payload):
        raise RuntimeError("boom")

    bus.subscribe("t.y", boom)
    bus.subscribe("t.y", seen.append)
    d, e = bus.publish("t.y", "go")
    assert seen == ["go"]
    assert d == 1 and e == 1


def t_once_subscription():
    bus, seen = _bus_with_sink()
    bus.subscribe("t.z", seen.append, once=True)
    bus.publish("t.z", 1)
    bus.publish("t.z", 2)
    assert seen == [1]


def t_priority_order():
    bus, seen = _bus_with_sink()
    bus.subscribe("p.t", lambda p: seen.append("low"), priority=0)
    bus.subscribe("p.t", lambda p: seen.append("high"), priority=10)
    bus.subscribe("p.t", lambda p: seen.append("mid"), priority=5)
    bus.publish("p.t")
    assert seen == ["high", "mid", "low"]


def t_dead_letters():
    bus, _ = _bus_with_sink()
    bus.publish("lonely.topic", {"k": 1})
    assert bus.dead_letters == [("lonely.topic", {"k": 1})]
    bus.subscribe("lonely.topic", lambda p: None)
    bus.publish("lonely.topic", 2)
    assert len(bus.dead_letters) == 1


def t_duplicate_subscribe_idempotent():
    bus, seen = _bus_with_sink()

    def handler(p):
        seen.append(p)

    off1 = bus.subscribe("dup.t", handler)
    off2 = bus.subscribe("dup.t", handler)
    d, _e = bus.publish("dup.t", 1)
    assert d == 1 and seen == [1]
    off1()
    bus.publish("dup.t", 2)
    assert seen == [1]
    assert bus.publish("dup.t", 3)[0] == 0


def t_stats():
    bus, seen = _bus_with_sink()

    def boom(_p):
        raise ValueError("x")

    bus.subscribe("s.t", seen.append)
    bus.subscribe("s.t", boom)
    bus.publish("s.t", 1)
    bus.publish("s.t", 2)
    bus.publish("no.subscriber", 3)
    assert bus.stats() == {"published": 3, "delivered": 2, "errors": 2}


def main():
    check("退订句柄", "REQ-1", t_unsubscribe)  # covers: REQ-1
    check("单段通配", "REQ-2", t_wildcard_one_segment)  # covers: REQ-2
    check("publish 计数", "REQ-3", t_publish_counts)  # covers: REQ-3
    check("错误隔离", "REQ-4", t_error_isolation)  # covers: REQ-4
    check("once 一次性", "REQ-5", t_once_subscription)  # covers: REQ-5
    check("优先级顺序", "REQ-6", t_priority_order)  # covers: REQ-6
    check("死信", "REQ-7", t_dead_letters)  # covers: REQ-7
    check("重复订阅幂等", "REQ-8", t_duplicate_subscribe_idempotent)  # covers: REQ-8
    check("统计口径", "REQ-9", t_stats)  # covers: REQ-9
    passed = sum(1 for _, _, ok, _ in CASES if ok)
    failed = len(CASES) - passed
    for name, req, ok, msg in CASES:
        print(("PASS" if ok else "FAIL"), req, name, msg)
    print(f"SUMMARY passed={passed} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
