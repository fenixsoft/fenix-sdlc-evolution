#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cross-02 隐藏功能测试（L2B 卡数据件）。

用法：python3 hidden_tests.py（cwd = 被测工作区根）；退出码 0 全过 / 1 有失败。
SUMMARY 行供 l2b_validate.py 解析；每个 check(...) 行以 `# covers: REQ-x`
注解对应需求（覆盖对账依据）。
"""
from __future__ import annotations

import sys

from resilience import Registry, RetryError, call_with_retry

CASES = []


def check(name, req, fn):
    try:
        fn()
        CASES.append((name, req, True, ""))
    except Exception as e:  # 测试收集器须吞住任意断言异常再统一上报
        CASES.append((name, req, False, f"{type(e).__name__}: {e}"))




def t_success_path():
    registry = Registry()
    out = call_with_retry(lambda: 42, registry, "fetch")
    assert out == 42
    assert registry.get("fetch.calls") == 1
    assert registry.get("fetch.success") == 1
    assert registry.get("fetch.retries") == 0
    assert registry.get("fetch.failures") == 0


def t_retry_then_success():
    registry = Registry()
    state = {"n": 0}
    sleeps = []

    def flaky():
        state["n"] += 1
        if state["n"] == 1:
            raise ValueError("once")
        return "ok"

    out = call_with_retry(flaky, registry, "flaky", attempts=3, sleep=sleeps.append)
    assert out == "ok"
    assert registry.get("flaky.calls") == 2
    assert registry.get("flaky.retries") == 1
    assert registry.get("flaky.success") == 1
    assert sleeps == [1]


def t_exhaustion():
    registry = Registry()
    sleeps = []

    def always_fail():
        raise KeyError("nope")

    try:
        call_with_retry(always_fail, registry, "dead", attempts=3, sleep=sleeps.append)
    except RetryError as e:
        assert e.name == "dead" and e.attempts == 3
    else:
        raise AssertionError("应抛 RetryError")
    assert registry.get("dead.calls") == 3
    assert registry.get("dead.failures") == 1
    assert registry.get("dead.success") == 0
    assert sleeps == [1, 2]


def main():
    check("成功路径", "REQ-1", t_success_path)  # covers: REQ-1
    check("重试路径", "REQ-2", t_retry_then_success)  # covers: REQ-2
    check("耗尽路径", "REQ-3", t_exhaustion)  # covers: REQ-3
    passed = sum(1 for _, _, ok, _ in CASES if ok)
    failed = len(CASES) - passed
    for name, req, ok, msg in CASES:
        print(("PASS" if ok else "FAIL"), req, name, msg)
    print(f"SUMMARY passed={passed} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
