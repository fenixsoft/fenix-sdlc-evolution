#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""api-05 隐藏功能测试（L2B 卡数据件）。

用法：python3 hidden_tests.py（cwd = 被测工作区根）；退出码 0 全过 / 1 有失败。
SUMMARY 行供 l2b_validate.py 解析；每个 check(...) 行以 `# covers: REQ-x`
注解对应需求（覆盖对账依据）。
"""
from __future__ import annotations

import sys

from service.api import register_attachment, register_batch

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


def _payload(**kw):
    base = {
        "owner": "u1", "filename": "a.png", "content_type": "image/png",
        "size_bytes": 100, "content": "hello-1", "created_at": 1_000_000,
    }
    base.update(kw)
    return base


def t_required_fields():
    state = {}
    for key in ("owner", "filename", "content_type", "size_bytes"):
        payload = _payload()
        payload.pop(key)
        expect_error(lambda p=payload: register_attachment(p, state), f"missing_field:{key}")


def t_type_whitelist():
    state = {}
    expect_error(lambda: register_attachment(_payload(content_type="video/mp4"), state),
                 "unsupported_type")
    assert register_attachment(_payload(content_type="text/plain"), state)["ok"] is True


def t_size_budget():
    state = {}
    expect_error(lambda: register_attachment(_payload(size_bytes=0), state), "invalid_size")
    expect_error(lambda: register_attachment(_payload(size_bytes="big"), state), "invalid_size")
    expect_error(lambda: register_attachment(_payload(size_bytes=11 * 1024 * 1024), state),
                 "too_large")
    assert register_attachment(_payload(size_bytes=10 * 1024 * 1024), state)["ok"] is True


def t_dedup():
    state = {}
    first = register_attachment(_payload(content="same"), state)
    assert first["duplicate"] is False
    second = register_attachment(_payload(content="same", filename="b.png"), state)
    assert second["duplicate"] is True
    assert second["attachment"] == first["attachment"]
    assert len(state["attachments"]) == 1


def t_quota():
    state = {"quota_bytes": 150}
    expect_error(lambda: register_attachment(_payload(size_bytes=200), state), "quota_exceeded")
    assert register_attachment(_payload(size_bytes=100), state)["ok"] is True
    expect_error(lambda: register_attachment(_payload(size_bytes=60, content="small-2"), state),
                 "quota_exceeded")


def t_path_sanitized():
    state = {}
    out = register_attachment(_payload(filename="../../etc/passwd"), state)
    att = out["attachment"]
    parts = att["path"].split("/")
    assert len(parts) == 3 and parts[0] == "u1" and parts[1] == att["sha256"][:2]
    assert att["path"] == f"u1/{att['sha256'][:2]}/{att['sha256']}"
    assert "/" not in att["filename"] and chr(92) not in att["filename"]


def t_lifecycle():
    state = {}
    out = register_attachment(_payload(created_at=1_000_000), state)
    assert out["attachment"]["purge_after"] == 1_000_000 + 30 * 86400
    out2 = register_attachment(_payload(created_at=1_000_000, retention_days=7, content="l7"), state)
    assert out2["attachment"]["purge_after"] == 1_000_000 + 7 * 86400


def t_batch_atomicity():
    state = {}
    expect_error(lambda: register_batch([_payload()] * 51, state), "batch_too_large")
    assert state.get("attachments", []) == []
    out = register_batch([_payload(content=f"c{i}") for i in range(3)], state)
    assert len(out["results"]) == 3 and len(state["attachments"]) == 3


def t_result_and_ids():
    state = {}
    r1 = register_attachment(_payload(), state)["attachment"]
    r2 = register_attachment(_payload(content="other"), state)["attachment"]
    assert r1["id"] == "att-00001" and r2["id"] == "att-00002"
    for key in ("id", "path", "sha256", "owner", "size_bytes"):
        assert key in r1


def main():
    check("必填项校验", "REQ-1", t_required_fields)  # covers: REQ-1
    check("类型白名单", "REQ-2", t_type_whitelist)  # covers: REQ-2
    check("大小预算", "REQ-3", t_size_budget)  # covers: REQ-3
    check("内容去重", "REQ-4", t_dedup)  # covers: REQ-4
    check("配额", "REQ-5", t_quota)  # covers: REQ-5
    check("路径规范", "REQ-6", t_path_sanitized)  # covers: REQ-6
    check("生命周期", "REQ-7", t_lifecycle)  # covers: REQ-7
    check("批量原子性", "REQ-8", t_batch_atomicity)  # covers: REQ-8
    check("结果与 id 序号", "REQ-9", t_result_and_ids)  # covers: REQ-9
    passed = sum(1 for _, _, ok, _ in CASES if ok)
    failed = len(CASES) - passed
    for name, req, ok, msg in CASES:
        print(("PASS" if ok else "FAIL"), req, name, msg)
    print(f"SUMMARY passed={passed} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
