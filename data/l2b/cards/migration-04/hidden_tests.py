#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""migration-04 隐藏功能测试（L2B 卡数据件）。

用法：python3 hidden_tests.py（cwd = 被测工作区根）；退出码 0 全过 / 1 有失败。
SUMMARY 行供 l2b_validate.py 解析；每个 check(...) 行以 `# covers: REQ-x`
注解对应需求（覆盖对账依据）。
"""
from __future__ import annotations

import sys

from client import ApiClient, ClientError

CASES = []


def check(name, req, fn):
    try:
        fn()
        CASES.append((name, req, True, ""))
    except Exception as e:  # 测试收集器须吞住任意断言异常再统一上报
        CASES.append((name, req, False, f"{type(e).__name__}: {e}"))




class FlakyTransport:
    """按脚本逐次返回/抛错的 transport。"""

    def __init__(self, script):
        self.script = list(script)
        self.calls = 0

    def __call__(self, path):
        self.calls += 1
        step = self.script[min(self.calls - 1, len(self.script) - 1)]
        if isinstance(step, Exception):
            raise step
        return step


def t_success_normalized():
    t = FlakyTransport([{"status": 200, "body": {"user": "u1"}}])
    out = ApiClient(t).fetch("/me")
    assert out == {"ok": True, "status": 200, "body": {"user": "u1"}}
    assert t.calls == 1


def t_client_error_no_retry():
    t = FlakyTransport([{"status": 404, "body": {"msg": "gone"}}])
    out = ApiClient(t, retries=3).fetch("/x")
    assert out["ok"] is False and out["status"] == 404 and out["error"] == "client"
    assert t.calls == 1


def t_server_retry_then_exhausted():
    t = FlakyTransport([{"status": 503, "body": None}])
    sleeps = []
    try:
        ApiClient(t, retries=2, sleep=sleeps.append).fetch("/x")
    except ClientError as e:
        assert e.category == "server"
    else:
        raise AssertionError("应抛 ClientError(server)")
    assert t.calls == 3
    assert sleeps == [1, 2]


def t_network_transient_recovery():
    t = FlakyTransport([ConnectionError("reset"), {"status": 200, "body": 1}])
    sleeps = []
    out = ApiClient(t, retries=2, sleep=sleeps.append).fetch("/x")
    assert out["ok"] is True and t.calls == 2 and sleeps == [1]
    t2 = FlakyTransport([ConnectionError("down")])
    try:
        ApiClient(t2, retries=1).fetch("/x")
    except ClientError as e:
        assert e.category == "network"
    else:
        raise AssertionError("应抛 ClientError(network)")
    assert t2.calls == 2


def t_timeout_category():
    t = FlakyTransport([TimeoutError("slow")])
    try:
        ApiClient(t, retries=2).fetch("/x")
    except ClientError as e:
        assert e.category == "timeout" and t.calls == 3
    else:
        raise AssertionError("应抛 ClientError(timeout)")


def t_sleep_only_on_retry():
    t = FlakyTransport([{"status": 200, "body": None}])
    sleeps = []
    ApiClient(t, retries=2, sleep=sleeps.append).fetch("/ok")
    assert sleeps == []
    t4 = FlakyTransport([{"status": 400, "body": None}])
    sleeps4 = []
    ApiClient(t4, retries=2, sleep=sleeps4.append).fetch("/bad")
    assert sleeps4 == []


def main():
    check("成功归一", "REQ-1", t_success_normalized)  # covers: REQ-1
    check("4xx 不重试", "REQ-2", t_client_error_no_retry)  # covers: REQ-2
    check("5xx 重试耗尽", "REQ-3", t_server_retry_then_exhausted)  # covers: REQ-3
    check("网络瞬时恢复", "REQ-4", t_network_transient_recovery)  # covers: REQ-4
    check("超时分类", "REQ-5", t_timeout_category)  # covers: REQ-5
    check("退避钩子", "REQ-6", t_sleep_only_on_retry)  # covers: REQ-6
    passed = sum(1 for _, _, ok, _ in CASES if ok)
    failed = len(CASES) - passed
    for name, req, ok, msg in CASES:
        print(("PASS" if ok else "FAIL"), req, name, msg)
    print(f"SUMMARY passed={passed} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
