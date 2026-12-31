#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cross-04 隐藏功能测试（L2B 卡数据件）。

用法：python3 hidden_tests.py（cwd = 被测工作区根）；退出码 0 全过 / 1 有失败。
SUMMARY 行供 l2b_validate.py 解析；每个 check(...) 行以 `# covers: REQ-x`
注解对应需求（覆盖对账依据）。
"""
from __future__ import annotations

import sys

from feature import FeatureGate

CASES = []


def check(name, req, fn):
    try:
        fn()
        CASES.append((name, req, True, ""))
    except Exception as e:  # 测试收集器须吞住任意断言异常再统一上报
        CASES.append((name, req, False, f"{type(e).__name__}: {e}"))




class Registry:
    def __init__(self):
        self.data = {}

    def incr(self, key, n=1):
        self.data[key] = self.data.get(key, 0) + n


class CountingLoader:
    def __init__(self, table=None, fail_keys=()):
        self.table = table or {}
        self.fail_keys = set(fail_keys)
        self.calls = []

    def __call__(self, key):
        self.calls.append(key)
        if key in self.fail_keys:
            raise RuntimeError("source down")
        return f"value:{key}"


def _gate(loader, flags=None):
    registry = Registry()
    cache = {}
    gate = FeatureGate(flags or {"feat_a": True, "feat_b": True},
                       cache, loader, registry)
    return gate, cache, registry, loader


def t_flag_off_degrades():
    loader = CountingLoader()
    gate, cache, registry, _ = _gate(loader, flags={"feat_a": False})
    assert gate.get("feat_a") is None
    assert loader.calls == [] and cache == {}
    assert registry.data == {"feature.feat_a.degraded": 1}
    assert gate.get("feat_missing_flag") is None


def t_cache_hit_short_circuit():
    loader = CountingLoader()
    gate, cache, registry, _ = _gate(loader)
    gate.get("feat_a")
    first_calls = list(loader.calls)
    assert gate.get("feat_a") == "value:feat_a"
    assert loader.calls == first_calls
    assert registry.data.get("feature.feat_a.hit") == 1
    assert registry.data.get("feature.feat_a.miss") == 1


def t_miss_loads_and_caches():
    loader = CountingLoader()
    gate, cache, registry, _ = _gate(loader)
    assert gate.get("feat_b") == "value:feat_b"
    assert cache == {"feat_b": "value:feat_b"}
    assert registry.data.get("feature.feat_b.miss") == 1


def t_loader_error_degrades():
    loader = CountingLoader(fail_keys=("feat_a",))
    gate, cache, registry, _ = _gate(loader)
    assert gate.get("feat_a") is None
    assert cache == {}
    assert registry.data.get("feature.feat_a.loader_error") == 1


def t_get_many_dedup():
    loader = CountingLoader()
    gate, _cache, _registry, _ = _gate(loader)
    out = gate.get_many(["feat_a", "feat_b", "feat_a"])
    assert out == {"feat_a": "value:feat_a", "feat_b": "value:feat_b"}
    assert sorted(loader.calls) == ["feat_a", "feat_b"]


def t_snapshot_isolated():
    loader = CountingLoader()
    gate, cache, _registry, _ = _gate(loader)
    gate.get("feat_a")
    snap = gate.snapshot()
    assert snap["cache_size"] == 1 and snap["flags"]["feat_a"] is True
    snap["flags"]["feat_a"] = False
    snap["flags"]["new"] = True
    assert gate.snapshot()["flags"]["feat_a"] is True
    assert "new" not in gate.snapshot()["flags"]


def main():
    check("开关关闭降级", "REQ-1", t_flag_off_degrades)  # covers: REQ-1
    check("缓存命中短路", "REQ-2", t_cache_hit_short_circuit)  # covers: REQ-2
    check("未命中回源", "REQ-3", t_miss_loads_and_caches)  # covers: REQ-3
    check("回源异常降级", "REQ-4", t_loader_error_degrades)  # covers: REQ-4
    check("批量去重", "REQ-5", t_get_many_dedup)  # covers: REQ-5
    check("快照隔离", "REQ-6", t_snapshot_isolated)  # covers: REQ-6
    passed = sum(1 for _, _, ok, _ in CASES if ok)
    failed = len(CASES) - passed
    for name, req, ok, msg in CASES:
        print(("PASS" if ok else "FAIL"), req, name, msg)
    print(f"SUMMARY passed={passed} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
