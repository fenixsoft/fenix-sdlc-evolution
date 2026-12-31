"""包级导入冒烟（跨特性保持稳定，P2P 种子）。

组装时落入迷你仓 tests/test_stable.py；c1↔c4 逐字节一致，是派生器 P2P
兄弟选取的稳定候选（D2：P2P 取同模块其余测试）。
"""

import l2_mini


def test_package_importable():
    assert l2_mini is not None
