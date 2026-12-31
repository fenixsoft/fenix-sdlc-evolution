#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""api-01 隐藏功能测试（L2B 卡数据件）。

用法：python3 hidden_tests.py（cwd = 被测工作区根）；退出码 0 全过 / 1 有失败。
SUMMARY 行供 l2b_validate.py 解析；每个 check(...) 行以 `# covers: REQ-x`
注解对应需求（覆盖对账依据）。
"""
from __future__ import annotations

import sys

from service.api import register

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


def t_username_rules():
    ok = {"username": "alice_01", "email": "a@b.co", "password": "passw0rd9"}
    assert register(ok)["ok"] is True
    expect_error(lambda: register({**ok, "username": "ab"}), "invalid_username")
    expect_error(lambda: register({**ok, "username": "x" * 21}), "invalid_username")
    expect_error(lambda: register({**ok, "username": "bad name"}), "invalid_username")
    expect_error(lambda: register({**ok, "username": "用户名"}), "invalid_username")


def t_email_and_secret_rules():
    base = {"username": "alice", "email": "A@B.CO", "password": "passw0rd9"}
    expect_error(lambda: register({**base, "email": "no-at-mark"}), "invalid_email")
    expect_error(lambda: register({**base, "email": "a b@c.co"}), "invalid_email")
    expect_error(lambda: register({**base, "password": "short1"}), "invalid_password")
    expect_error(lambda: register({**base, "password": "nodigitpassword"}), "invalid_password")
    expect_error(lambda: register({**base, "password": "12345678"}), "invalid_password")


def t_success_and_payload():
    out = register({"username": "Bob", "email": "Bob@Example.COM", "password": "passw0rd9"})
    assert out == {"ok": True, "username": "Bob", "email": "bob@example.com"}
    expect_error(lambda: register("not-a-dict"), "invalid_payload")
    expect_error(lambda: register(None), "invalid_payload")


def main():
    check("用户名规则", "REQ-1", t_username_rules)  # covers: REQ-1
    check("邮箱与密码规则", "REQ-2", t_email_and_secret_rules)  # covers: REQ-2
    check("成功结构与入参防御", "REQ-3", t_success_and_payload)  # covers: REQ-3
    passed = sum(1 for _, _, ok, _ in CASES if ok)
    failed = len(CASES) - passed
    for name, req, ok, msg in CASES:
        print(("PASS" if ok else "FAIL"), req, name, msg)
    print(f"SUMMARY passed={passed} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
