"""遗留指标（v1）：全局 dict + incr，无命名规范无维度。

这是待集成的遗留模块（v1 契约）：
    COUNTERS["x"] += 1
缺陷：键名各模块自起一套（有的点分有的下划线），聚合时对不上。
"""
from __future__ import annotations

COUNTERS = {}


def incr(name, n=1):
    COUNTERS[name] = COUNTERS.get(name, 0) + n
