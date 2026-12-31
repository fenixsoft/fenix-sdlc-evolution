"""遗留功能开关（v1）：散落的 if FLAGS.get(...)，无缓存无降级无指标。

这是待集成的遗留模块（v1 契约）：
    FLAGS = {"feat_a": True}
    if FLAGS.get("feat_a"): ...
缺陷：开关关闭时调用方各自 fallback，口径不一；数据加载无缓存无计数。
"""
from __future__ import annotations

FLAGS = {"feat_a": True}


def flag_enabled(key):
    return bool(FLAGS.get(key))
