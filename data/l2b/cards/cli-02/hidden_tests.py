#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cli-02 隐藏功能测试（L2B 卡数据件）。

用法：python3 hidden_tests.py（cwd = 被测工作区根）；退出码 0 全过 / 1 有失败。
SUMMARY 行供 l2b_validate.py 解析；每个 check(...) 行以 `# covers: REQ-x`
注解对应需求（覆盖对账依据）。
"""
from __future__ import annotations

import sys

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


def _make_file(tmp, content):
    path = os.path.join(tmp, "sample.txt")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(content)
    return path


SAMPLE = "hello world\n第二行 文本\n"


def t_default_counts(tmp_path=None):
    import tempfile
    tmp = tempfile.mkdtemp()
    path = _make_file(tmp, SAMPLE)
    p = run_cli([path])
    assert p.returncode == 0
    assert p.stdout.split() == ["2", "4", str(len(SAMPLE.encode("utf-8")))]


def t_flag_columns(tmp_path=None):
    import tempfile
    tmp = tempfile.mkdtemp()
    path = _make_file(tmp, SAMPLE)
    assert run_cli(["-l", path]).stdout.strip() == "2"
    assert run_cli(["-w", path]).stdout.strip() == "4"
    assert run_cli(["-c", path]).stdout.strip() == str(len(SAMPLE.encode("utf-8")))
    out = run_cli(["-lw", path]).stdout.split()
    assert out == ["2", "4"]


def t_missing_file_and_stdin(tmp_path=None):
    p = run_cli(["/nonexistent/file.txt"])
    expect_rc2(p)
    pipe = subprocess.run([PY, "-m", "toolcli"], input="a b\nc\n",
                          capture_output=True, text=True, cwd=None)
    assert pipe.returncode == 0 and pipe.stdout.split() == ["2", "3", "6"]


def main():
    check("默认三列", "REQ-1", t_default_counts)  # covers: REQ-1
    check("选项裁剪", "REQ-2", t_flag_columns)  # covers: REQ-2
    check("缺文件与 stdin", "REQ-3", t_missing_file_and_stdin)  # covers: REQ-3
    passed = sum(1 for _, _, ok, _ in CASES if ok)
    failed = len(CASES) - passed
    for name, req, ok, msg in CASES:
        print(("PASS" if ok else "FAIL"), req, name, msg)
    print(f"SUMMARY passed={passed} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
