#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cross-03 隐藏功能测试（L2B 卡数据件）。

用法：python3 hidden_tests.py（cwd = 被测工作区根）；退出码 0 全过 / 1 有失败。
SUMMARY 行供 l2b_validate.py 解析；每个 check(...) 行以 `# covers: REQ-x`
注解对应需求（覆盖对账依据）。
"""
from __future__ import annotations

import sys

import json
from pipeline import Pipeline

CASES = []


def check(name, req, fn):
    try:
        fn()
        CASES.append((name, req, True, ""))
    except Exception as e:  # 测试收集器须吞住任意断言异常再统一上报
        CASES.append((name, req, False, f"{type(e).__name__}: {e}"))




def _pipe():
    rows = []
    pipe = Pipeline(sink=rows.append)
    return pipe, rows


def t_parse_gate():
    pipe, rows = _pipe()
    ran = []
    pipe.register("go", executor=lambda p, c: ran.append(p))
    for bad in (None, "x", {"action": "go"}, {"payload": {}},
                {"action": 1, "payload": {}}, {"action": "go", "payload": []}):
        out = pipe.run(bad)
        assert out["ok"] is False and out["error"] == "invalid_command", bad
    assert ran == []


def t_validation_and_unknown():
    pipe, _rows = _pipe()
    pipe.register("pay", validator=lambda p: p.get("cents", 0) > 0,
                  executor=lambda p, c: p["cents"])
    assert pipe.run({"action": "pay", "payload": {"cents": -1}})["error"] == "invalid_payload"
    assert pipe.run({"action": "pay", "payload": {"cents": 5}})["ok"] is True
    assert pipe.run({"action": "ghost", "payload": {}})["error"] == "unknown_action"


def t_execution_and_context():
    pipe, _rows = _pipe()
    seen = {}
    pipe.register("ctx", executor=lambda p, c: seen.update({"p": p, "c": c}) or (p, c))
    out = pipe.run({"action": "ctx", "payload": {"a": 1}})
    assert out["ok"] is True and out["result"] == ({"a": 1}, {})
    assert seen["c"] == {}
    out2 = pipe.run({"action": "ctx", "payload": {"a": 2}}, context={"tenant": "t1"})
    assert out2["result"] == ({"a": 2}, {"tenant": "t1"})
    pipe.register("boom", executor=lambda p, c: (_ for _ in ()).throw(RuntimeError("x")))
    out3 = pipe.run({"action": "boom", "payload": {}})
    assert out3["ok"] is False and out3["error"] == "executor_error"


def t_audit_rows_and_ids():
    pipe, rows = _pipe()
    pipe.register("a", executor=lambda p, c: 1)
    r1 = pipe.run({"action": "a", "payload": {}})
    r2 = pipe.run({"action": "a", "payload": {}})
    assert [json.loads(r)["audit_id"] for r in rows] == [1, 2]
    assert r1["audit_id"] == 1 and r2["audit_id"] == 2
    pipe.run({"action": "??"})
    rows3 = [json.loads(r) for r in rows]
    assert rows3[-1]["audit_id"] == 3 and rows3[-1]["ok"] is False


def t_secret_masking():
    pipe, rows = _pipe()
    got = {}
    pipe.register("login", executor=lambda p, c: got.update(p))
    pipe.run({"action": "login",
              "payload": {"user": "u", "Password": "p1", "api_secret": "s1"}})
    assert got == {"user": "u", "Password": "p1", "api_secret": "s1"}
    row = json.loads(rows[-1])
    assert row["payload"]["user"] == "u"
    assert row["payload"]["Password"] == "***"
    assert row["payload"]["api_secret"] == "***"


def t_no_sink_mode():
    pipe = Pipeline()
    pipe.register("quiet", executor=lambda p, c: "fine")
    out = pipe.run({"action": "quiet", "payload": {}})
    assert out == {"ok": True, "result": "fine", "audit_id": None}


def main():
    check("解析门", "REQ-1", t_parse_gate)  # covers: REQ-1
    check("校验与未知 action", "REQ-2", t_validation_and_unknown)  # covers: REQ-2
    check("执行与上下文", "REQ-3", t_execution_and_context)  # covers: REQ-3
    check("审计行与 id", "REQ-4", t_audit_rows_and_ids)  # covers: REQ-4
    check("脱敏", "REQ-5", t_secret_masking)  # covers: REQ-5
    check("无 sink 模式", "REQ-6", t_no_sink_mode)  # covers: REQ-6
    passed = sum(1 for _, _, ok, _ in CASES if ok)
    failed = len(CASES) - passed
    for name, req, ok, msg in CASES:
        print(("PASS" if ok else "FAIL"), req, name, msg)
    print(f"SUMMARY passed={passed} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
