#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cross-01 隐藏功能测试（L2B 卡数据件）。

用法：python3 hidden_tests.py（cwd = 被测工作区根）；退出码 0 全过 / 1 有失败。
SUMMARY 行供 l2b_validate.py 解析；每个 check(...) 行以 `# covers: REQ-x`
注解对应需求（覆盖对账依据）。
"""
from __future__ import annotations

import sys

import io
import json
from appcore.logging import setup_logging

CASES = []


def check(name, req, fn):
    try:
        fn()
        CASES.append((name, req, True, ""))
    except Exception as e:  # 测试收集器须吞住任意断言异常再统一上报
        CASES.append((name, req, False, f"{type(e).__name__}: {e}"))




def _logger(**cfg):
    buf = io.StringIO()
    return setup_logging(cfg, stream=buf), buf


def t_level_filtering():
    logger, buf = _logger(level="INFO")
    logger.log("DEBUG", "被过滤")
    logger.log("INFO", "info-in")
    logger.log("ERROR", "error-in")
    out = buf.getvalue()
    assert "被过滤" not in out
    assert "INFO info-in" in out and "ERROR error-in" in out
    dbg, buf2 = _logger(level="DEBUG")
    dbg.log("DEBUG", "debug-in")
    assert "debug-in" in buf2.getvalue()


def t_formats():
    logger, buf = _logger(level="INFO")
    logger.log("WARNING", "提示 中文")
    assert buf.getvalue() == "WARNING 提示 中文\n"
    jlogger, jbuf = _logger(level="INFO", format="json")
    jlogger.log("WARNING", "提示 中文")
    row = json.loads(jbuf.getvalue())
    assert row == {"level": "WARNING", "msg": "提示 中文"}
    assert "中文" in jbuf.getvalue()


def t_defaults_and_guards():
    logger, buf = _logger()
    logger.log("INFO", "默认INFO级可见")
    logger.log("DEBUG", "默认DEBUG级不可见")
    out = buf.getvalue()
    assert "默认INFO级可见" in out and "默认DEBUG级不可见" not in out
    try:
        setup_logging({"level": "LOUD"}, stream=io.StringIO())
    except ValueError as e:
        assert "unknown_level:LOUD" in str(e)
    else:
        raise AssertionError("应抛 unknown_level")


def main():
    check("级别过滤", "REQ-1", t_level_filtering)  # covers: REQ-1
    check("双格式", "REQ-2", t_formats)  # covers: REQ-2
    check("缺省与防御", "REQ-3", t_defaults_and_guards)  # covers: REQ-3
    passed = sum(1 for _, _, ok, _ in CASES if ok)
    failed = len(CASES) - passed
    for name, req, ok, msg in CASES:
        print(("PASS" if ok else "FAIL"), req, name, msg)
    print(f"SUMMARY passed={passed} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
