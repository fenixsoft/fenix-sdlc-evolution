"""text 模块行为测试（c1 基线种子：仅 normalize）。

组装时作为 tests/test_sample.py 的 c1 版本落入迷你仓历史（见本目录 README）。
"""

from l2_mini.text import normalize


def test_normalize_folds_whitespace():
    assert normalize("a\n  b") == "a b"


def test_normalize_strips():
    assert normalize("  x  ") == "x"
