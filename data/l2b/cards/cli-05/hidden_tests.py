#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cli-05 隐藏功能测试（L2B 卡数据件）。

用法：python3 hidden_tests.py（cwd = 被测工作区根）；退出码 0 全过 / 1 有失败。
SUMMARY 行供 l2b_validate.py 解析；每个 check(...) 行以 `# covers: REQ-x`
注解对应需求（覆盖对账依据）。
"""
from __future__ import annotations

import sys

import json
import os
import tempfile

CASES = []


def check(name, req, fn):
    try:
        fn()
        CASES.append((name, req, True, ""))
    except Exception as e:  # 测试收集器须吞住任意断言异常再统一上报
        CASES.append((name, req, False, f"{type(e).__name__}: {e}"))


import subprocess
import sys

PY = sys.executable


def run_cli(args, cwd=None):
    """黑盒驱动：python3 -m toolcli <args>（cwd 缺省 = 工作区根）。"""
    return subprocess.run([PY, "-m", "toolcli"] + list(args),
                          capture_output=True, text=True, cwd=cwd)


def expect_rc2(proc):
    assert proc.returncode == 2, f"期望退出码 2，实际 {proc.returncode}（stderr={proc.stderr!r}）"
    assert proc.stderr.strip() != "", "用法错误应向 stderr 写说明"


def _store_path():
    tmp = tempfile.mkdtemp()
    return os.path.join(tmp, "todo.json")


def _rows(proc):
    return [l for l in proc.stdout.splitlines() if l.strip()]


def t_add_and_ids():
    path = _store_path()
    a = run_cli(["todo", "add", "任务一", "--file", path])
    assert a.returncode == 0 and a.stdout.strip() == "1"
    b = run_cli(["todo", "add", "任务二", "-p", "high", "--file", path])
    assert b.stdout.strip() == "2"
    run_cli(["todo", "rm", "2", "--file", path])
    c = run_cli(["todo", "add", "任务三", "--file", path])
    assert c.stdout.strip() == "3", "删除后 id 不得复用"
    d = run_cli(["todo", "add", "缺省prio", "--file", path])
    rows = _rows(run_cli(["todo", "list", "--all", "--file", path]))
    assert any("(mid)" in r for r in rows if "缺省prio" in r)


def t_list_order_and_filter():
    path = _store_path()
    for text, prio in (("低优先", "low"), ("高优先", "high"), ("中优先", "mid"), ("已办", "low")):
        run_cli(["todo", "add", text, "-p", prio, "--file", path])
    run_cli(["todo", "done", "4", "--file", path])
    rows = _rows(run_cli(["todo", "list", "--file", path]))
    assert [r.split()[0] for r in rows] == ["[2]", "[3]", "[1]"]
    rows_all = _rows(run_cli(["todo", "list", "--all", "--file", path]))
    assert any("[done]" in r for r in rows_all if "已办" in r)


def t_done_and_rm_errors():
    path = _store_path()
    run_cli(["todo", "add", "唯一任务", "--file", path])
    expect_rc2(run_cli(["todo", "done", "99", "--file", path]))
    assert run_cli(["todo", "done", "1", "--file", path]).returncode == 0
    expect_rc2(run_cli(["todo", "rm", "99", "--file", path]))
    assert run_cli(["todo", "rm", "1", "--file", path]).returncode == 0
    assert _rows(run_cli(["todo", "list", "--all", "--file", path])) == []


def t_search_case_insensitive():
    path = _store_path()
    run_cli(["todo", "add", "Buy Milk", "--file", path])
    run_cli(["todo", "add", "write report", "--file", path])
    rows = _rows(run_cli(["todo", "search", "milk", "--file", path]))
    assert len(rows) == 1 and "Buy Milk" in rows[0]
    rows2 = _rows(run_cli(["todo", "search", "REPORT", "--file", path]))
    assert len(rows2) == 1 and "write report" in rows2[0]


def t_persistence():
    path = _store_path()
    run_cli(["todo", "add", "跨进程任务", "-p", "high", "--file", path])
    with open(path, encoding="utf-8") as fh:
        store = json.load(fh)
    assert store["seq"] == 1 and store["tasks"][0]["text"] == "跨进程任务"
    run_cli(["todo", "add", "第二条", "--file", path])
    with open(path, encoding="utf-8") as fh:
        store2 = json.load(fh)
    assert store2["seq"] == 2, "seq 不得回退"


def t_tags():
    path = _store_path()
    run_cli(["todo", "add", "带标签A", "-t", "work", "-t", "urgent", "--file", path])
    run_cli(["todo", "add", "带标签B", "-t", "home", "--file", path])
    rows = _rows(run_cli(["todo", "list", "--by-tag", "work", "--file", path]))
    assert len(rows) == 1 and "带标签A" in rows[0]


def t_exit_codes():
    path = _store_path()
    expect_rc2(run_cli(["todo", "frobnicate", "--file", path]))
    expect_rc2(run_cli(["todo", "--file", path]))
    expect_rc2(run_cli(["todo", "add", "--file", path]))


def t_stats():
    path = _store_path()
    for i in range(3):
        run_cli(["todo", "add", f"t{i}", "--file", path])
    run_cli(["todo", "done", "1", "--file", path])
    out = run_cli(["todo", "stats", "--file", path])
    assert out.stdout.strip() == "total=3 open=2 done=1"


def main():
    check("add 与 id 规则", "REQ-1", t_add_and_ids)  # covers: REQ-1
    check("list 排序过滤", "REQ-2", t_list_order_and_filter)  # covers: REQ-2
    check("done 与坏 id", "REQ-3", t_done_and_rm_errors)  # covers: REQ-3
    check("rm", "REQ-4", t_done_and_rm_errors)  # covers: REQ-4
    check("大小写不敏感检索", "REQ-5", t_search_case_insensitive)  # covers: REQ-5
    check("持久化", "REQ-6", t_persistence)  # covers: REQ-6
    check("标签", "REQ-7", t_tags)  # covers: REQ-7
    check("退出码约定", "REQ-8", t_exit_codes)  # covers: REQ-8
    check("stats", "REQ-9", t_stats)  # covers: REQ-9
    passed = sum(1 for _, _, ok, _ in CASES if ok)
    failed = len(CASES) - passed
    for name, req, ok, msg in CASES:
        print(("PASS" if ok else "FAIL"), req, name, msg)
    print(f"SUMMARY passed={passed} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
