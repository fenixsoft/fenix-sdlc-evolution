#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cli-01 隐藏功能测试（L2B 卡数据件）。

用法：python3 hidden_tests.py（cwd = 被测工作区根）；退出码 0 全过 / 1 有失败。
SUMMARY 行供 l2b_validate.py 解析；每个 check(...) 行以 `# covers: REQ-x`
注解对应需求（覆盖对账依据）。
"""
from __future__ import annotations

import sys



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


def t_len_convert():
    p = run_cli(["len", "2", "km", "m"])
    assert p.returncode == 0 and p.stdout.strip() == "2000"
    p2 = run_cli(["len", "1.5", "m", "cm"])
    assert p2.stdout.strip() == "150"
    p3 = run_cli(["len", "1", "mi", "ft"])
    assert abs(float(p3.stdout) - 5280.0) < 0.01


def t_weight_convert():
    p = run_cli(["weight", "500", "g", "kg"])
    assert p.returncode == 0 and p.stdout.strip() == "0.5"
    p2 = run_cli(["weight", "1", "t", "lb"])
    assert abs(float(p2.stdout) - 2204.6226) < 0.01


def t_bad_unit_and_value():
    p = run_cli(["len", "1", "m", "ly"])
    expect_rc2(p)
    assert p.stdout.strip() == ""
    p2 = run_cli(["len", "abc", "m", "km"])
    expect_rc2(p2)


def t_usage():
    p = run_cli([])
    expect_rc2(p)
    low = p.stderr.lower()
    assert "usage" in low and "len" in low and "weight" in low
    expect_rc2(run_cli(["volume", "1", "l", "ml"]))


def main():
    check("长度换算", "REQ-1", t_len_convert)  # covers: REQ-1
    check("重量换算", "REQ-1", t_weight_convert)  # covers: REQ-1
    check("未知单位与非法数值", "REQ-2", t_bad_unit_and_value)  # covers: REQ-2
    check("usage 说明", "REQ-3", t_usage)  # covers: REQ-3
    passed = sum(1 for _, _, ok, _ in CASES if ok)
    failed = len(CASES) - passed
    for name, req, ok, msg in CASES:
        print(("PASS" if ok else "FAIL"), req, name, msg)
    print(f"SUMMARY passed={passed} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
