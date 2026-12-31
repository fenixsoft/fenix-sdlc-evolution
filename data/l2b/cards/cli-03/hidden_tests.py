#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cli-03 隐藏功能测试（L2B 卡数据件）。

用法：python3 hidden_tests.py（cwd = 被测工作区根）；退出码 0 全过 / 1 有失败。
SUMMARY 行供 l2b_validate.py 解析；每个 check(...) 行以 `# covers: REQ-x`
注解对应需求（覆盖对账依据）。
"""
from __future__ import annotations

import sys

import io
import json
import os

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


CSV_SAMPLE = "name,age,city\nalice,30,杭州\nbob,25,北京\ncarol,35,杭州\n"


def _make_csv(tmp, content=CSV_SAMPLE):
    path = os.path.join(tmp, "in.csv")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(content)
    return path


def _read_csv_rows(proc):
    import csv as _csv
    return list(_csv.DictReader(io.StringIO(proc.stdout)))


def t_columns():
    import tempfile
    path = _make_csv(tempfile.mkdtemp())
    p = run_cli(["-c", "age,name", path])
    assert p.returncode == 0
    rows = _read_csv_rows(p)
    assert all(list(r.keys()) == ["age", "name"] for r in rows)
    assert rows[0] == {"age": "30", "name": "alice"}


def t_where():
    import tempfile
    path = _make_csv(tempfile.mkdtemp())
    rows = _read_csv_rows(run_cli(["--where", "age>=30", path]))
    assert [r["name"] for r in rows] == ["alice", "carol"]
    rows2 = _read_csv_rows(run_cli(["--where", "age>99", path]))
    assert rows2 == [] and "name" in run_cli(["--where", "age>99", path]).stdout


def t_sort():
    import tempfile
    path = _make_csv(tempfile.mkdtemp())
    asc = _read_csv_rows(run_cli(["--sort", "age", path]))
    assert [r["name"] for r in asc] == ["bob", "alice", "carol"]
    desc = _read_csv_rows(run_cli(["--sort", "-age", path]))
    assert [r["name"] for r in desc] == ["carol", "alice", "bob"]


def t_unique():
    import tempfile
    dup = "name,age\nx,1\nx,1\ny,2\n"
    path = _make_csv(tempfile.mkdtemp(), dup)
    rows = _read_csv_rows(run_cli(["--unique", path]))
    assert [r["name"] for r in rows] == ["x", "y"]


def t_json_format():
    import tempfile
    path = _make_csv(tempfile.mkdtemp())
    p = run_cli(["--format", "json", path])
    data = json.loads(p.stdout)
    assert data[0] == {"name": "alice", "age": "30", "city": "杭州"}
    assert len(data) == 3


def t_header_only():
    import tempfile
    path = _make_csv(tempfile.mkdtemp(), "name,age\n")
    p = run_cli([path])
    assert p.returncode == 0 and p.stdout.strip() == "name,age"
    assert json.loads(run_cli(["--format", "json", path]).stdout) == []


def main():
    check("列选择", "REQ-1", t_columns)  # covers: REQ-1
    check("数值过滤", "REQ-2", t_where)  # covers: REQ-2
    check("排序口径", "REQ-3", t_sort)  # covers: REQ-3
    check("整行去重", "REQ-4", t_unique)  # covers: REQ-4
    check("json 输出", "REQ-5", t_json_format)  # covers: REQ-5
    check("空数据语义", "REQ-6", t_header_only)  # covers: REQ-6
    passed = sum(1 for _, _, ok, _ in CASES if ok)
    failed = len(CASES) - passed
    for name, req, ok, msg in CASES:
        print(("PASS" if ok else "FAIL"), req, name, msg)
    print(f"SUMMARY passed={passed} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
