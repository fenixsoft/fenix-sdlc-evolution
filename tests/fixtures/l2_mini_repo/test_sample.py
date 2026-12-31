"""text 与 table 模块行为测试（c4 终版种子）。

组装时作为 tests/test_sample.py 的 c4 终版落入迷你仓历史；派生后即任务包
hidden_tests.py 的同源内容（slugify/table 行为测试在 base 上失败）。
"""

from l2_mini.table import simple_table
from l2_mini.text import normalize, slugify


def test_normalize_folds_whitespace():
    assert normalize("a\n  b") == "a b"


def test_normalize_strips():
    assert normalize("  x  ") == "x"


def test_slugify_basic():
    assert slugify("Hello World") == "hello-world"


def test_slugify_keeps_hyphen_input():
    assert slugify("a  b-c") == "a-b-c"


def test_simple_table_two_rows():
    out = simple_table([[1, 2], [3, 4]], ["a", "b"])
    assert out == "a | b\n1 | 2\n3 | 4"


def test_simple_table_stringify():
    out = simple_table([[True, None]], ["x", "y"])
    assert out.startswith("x | y")
