#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cli-04 隐藏功能测试（L2B 卡数据件）。

用法：python3 hidden_tests.py（cwd = 被测工作区根）；退出码 0 全过 / 1 有失败。
SUMMARY 行供 l2b_validate.py 解析；每个 check(...) 行以 `# covers: REQ-x`
注解对应需求（覆盖对账依据）。
"""
from __future__ import annotations

import sys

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


def _make_tree():
    """root/a.txt(10) root/b.txt(20) root/.hidden(5) root/sub/c.txt(30)"""
    root = tempfile.mkdtemp()
    def put(rel, size):
        path = os.path.join(root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(b"x" * size)
    put("a.txt", 10)
    put("b.txt", 20)
    put(".hidden", 5)
    put("sub/c.txt", 30)
    return root


def _lines(proc):
    return proc.stdout.splitlines()


def t_tree_and_indent():
    root = _make_tree()
    lines = _lines(run_cli([root]))
    assert lines[0].startswith("a.txt 10")
    assert lines[1].startswith("b.txt 20")
    sub_line = [l for l in lines if l.startswith("sub ")][0]
    assert not sub_line.startswith(" ")
    c_line = [l for l in lines if l.strip().startswith("c.txt")][0]
    assert c_line.startswith("  c.txt"), c_line
    assert ".hidden" not in run_cli([root]).stdout


def t_all_flag():
    root = _make_tree()
    assert ".hidden 5" in _lines(run_cli(["--all", root]))


def t_flat():
    root = _make_tree()
    lines = _lines(run_cli(["--flat", root]))
    assert all(not l.startswith(" ") for l in lines)
    assert any(l.startswith("c.txt") for l in lines)


def t_sizes_and_human():
    root = _make_tree()
    lines = _lines(run_cli([root]))
    sub_size = [l for l in lines if l.startswith("sub ")][0].split()[1]
    assert sub_size == "30"
    human = _lines(run_cli(["--human", root]))
    assert any(l.startswith("a.txt 10B") for l in human)
    total_line = [l for l in human if l.startswith("TOTAL")][0]
    assert total_line == "TOTAL 60B"


def t_sort_modes():
    root = _make_tree()
    lines = _lines(run_cli(["--sort", "-name", root]))
    assert lines[0].startswith("b.txt") or lines[0].startswith("sub")
    names = [l.split()[0] for l in lines if not l.startswith("TOTAL")]
    assert names.index("b.txt") < names.index("a.txt")
    big = _make_tree()
    with open(os.path.join(big, "b.txt"), "wb") as fh:
        fh.write(b"y" * 500)
    size_first = _lines(run_cli(["--sort", "size", big]))[0]
    assert size_first.startswith("b.txt 500") or size_first.startswith("sub ")


def t_depth_and_total():
    root = _make_tree()
    lines = _lines(run_cli(["--depth", "1", root]))
    assert not any(l.strip().startswith("c.txt") for l in lines)
    assert lines[-1] == "TOTAL 60"
    assert _lines(run_cli([root]))[-1] == "TOTAL 60"
    assert _lines(run_cli(["--all", root]))[-1] == "TOTAL 65"


def main():
    check("树形与缩进", "REQ-1", t_tree_and_indent)  # covers: REQ-1
    check("隐藏项", "REQ-2", t_all_flag)  # covers: REQ-2
    check("平铺", "REQ-3", t_flat)  # covers: REQ-3
    check("大小与人类可读", "REQ-4", t_sizes_and_human)  # covers: REQ-4
    check("排序模式", "REQ-5", t_sort_modes)  # covers: REQ-5
    check("深度限制与 TOTAL", "REQ-6", t_depth_and_total)  # covers: REQ-6
    passed = sum(1 for _, _, ok, _ in CASES if ok)
    failed = len(CASES) - passed
    for name, req, ok, msg in CASES:
        print(("PASS" if ok else "FAIL"), req, name, msg)
    print(f"SUMMARY passed={passed} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
