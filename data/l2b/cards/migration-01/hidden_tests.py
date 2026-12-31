#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""migration-01 隐藏功能测试（L2B 卡数据件）。

用法：python3 hidden_tests.py（cwd = 被测工作区根）；退出码 0 全过 / 1 有失败。
SUMMARY 行供 l2b_validate.py 解析；每个 check(...) 行以 `# covers: REQ-x`
注解对应需求（覆盖对账依据）。
"""
from __future__ import annotations

import sys

import os
from config import Config

CASES = []


def check(name, req, fn):
    try:
        fn()
        CASES.append((name, req, True, ""))
    except Exception as e:  # 测试收集器须吞住任意断言异常再统一上报
        CASES.append((name, req, False, f"{type(e).__name__}: {e}"))




def _make_cfg(tmp, content):
    import tempfile
    path = os.path.join(tempfile.mkdtemp(dir=tmp), "app.cfg")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(content)
    return path


CFG = "# 注释\nport = 8080\ndebug=true\nname = my app\nnegative = -5\n"


def t_parse_legacy_semantics(tmp_path=None):
    import tempfile
    path = _make_cfg(tempfile.mkdtemp(), CFG)
    cfg = Config(path, env={})
    assert cfg.get("port") == 8080
    assert cfg.get("debug") is True
    assert cfg.get("name") == "my app"
    assert cfg.get("negative") == -5
    assert cfg.get("ghost", "dft") == "dft"
    assert Config("/nonexistent/x.cfg", env={}).get("port") is None


def t_type_inference(tmp_path=None):
    import tempfile
    content = "a=TRUE\nb=False\nc=0\nd=x9\ne=-12\n"
    cfg = Config(_make_cfg(tempfile.mkdtemp(), content), env={})
    assert cfg.get("a") is True and cfg.get("b") is False
    assert cfg.get("c") == 0 and cfg.get("e") == -12
    assert cfg.get("d") == "x9"


def t_env_override(tmp_path=None):
    import tempfile
    path = _make_cfg(tempfile.mkdtemp(), CFG)
    cfg = Config(path, env={"APP_PORT": "9090", "APP_DEBUG": "false"})
    assert cfg.get("port") == 9090
    assert cfg.get("debug") is False
    assert cfg.get("name") == "my app"
    dotted = Config(
        _make_cfg(tempfile.mkdtemp(), "db.host=h1\n"),
        env={"APP_DB_HOST": "h2"},
    )
    assert dotted.get("db.host") == "h2"


def main():
    check("v1 解析语义保留", "REQ-1", t_parse_legacy_semantics)  # covers: REQ-1
    check("类型推断", "REQ-2", t_type_inference)  # covers: REQ-2
    check("环境变量覆盖", "REQ-3", t_env_override)  # covers: REQ-3
    passed = sum(1 for _, _, ok, _ in CASES if ok)
    failed = len(CASES) - passed
    for name, req, ok, msg in CASES:
        print(("PASS" if ok else "FAIL"), req, name, msg)
    print(f"SUMMARY passed={passed} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
