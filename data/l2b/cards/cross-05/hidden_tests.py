#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""cross-05 隐藏功能测试（L2B 卡数据件）。

用法：python3 hidden_tests.py（cwd = 被测工作区根）；退出码 0 全过 / 1 有失败。
SUMMARY 行供 l2b_validate.py 解析；每个 check(...) 行以 `# covers: REQ-x`
注解对应需求（覆盖对账依据）。
"""
from __future__ import annotations

import sys

import json
from syncer.engine import Syncer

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


def _sink_collector(store):
    def _sink(records):
        store.extend(records)
        return len(records)
    return _sink


def _records():
    return [
        {"id": 1, "name": "  alpha  ", "qty": 3},
        {"id": 2, "name": "beta"},
        {"name": "no-id", "qty": 1},
        {"id": 4, "name": "   ", "qty": 1},
        {"id": 5, "name": "gamma", "qty": "many"},
        {"id": 6, "name": "delta", "qty": True},
        {"id": 7, "name": "epsilon", "qty": 2},
    ]


def _fresh(registry=True):
    store = []
    state = {"seen_ids": [], "checkpoint": 0, "dead_letters": []}
    reg = Registry() if registry else None
    audit_rows = []
    syncer = Syncer(_records(), _sink_collector(store), state, registry=reg,
                    audit=audit_rows.append, batch_size=2)
    return syncer, store, state, reg, audit_rows


def t_full_chain_write():
    syncer, store, state, _reg, _audit = _fresh()
    out = syncer.run()
    assert out["written"] == len(store)
    assert {r["id"] for r in store} == {1, 2, 7}
    assert out["dead"] == 4 and out["skipped"] == 0
    assert out["checkpoint"] == 4


def t_transform_defaults():
    syncer, store, _state, _reg, _audit = _fresh()
    syncer.run()
    by_id = {r["id"]: r for r in store}
    assert by_id[1] == {"id": 1, "name": "alpha", "qty": 3}
    assert by_id[2] == {"id": 2, "name": "beta", "qty": 1}


def t_dead_gating():
    syncer, store, state, _reg, _audit = _fresh()
    syncer.run()
    assert len(state["dead_letters"]) == 4
    assert {r["id"] for r in store} == {1, 2, 7}, "死信不得写出"


def t_dead_structure():
    syncer, _store, state, _reg, _audit = _fresh()
    syncer.run()
    by_reason = {}
    for d in state["dead_letters"]:
        by_reason.setdefault(d["reason"], []).append(d["record"])
    assert by_reason["missing_id"] == [{"name": "no-id", "qty": 1}]
    assert by_reason["missing_name"] == [{"id": 4, "name": "   ", "qty": 1}]
    assert [r["id"] for r in by_reason["bad_qty"]] == [5, 6]
    assert all("record" in d for d in state["dead_letters"])


def t_idempotent_skip():
    syncer, store, state, _reg, _audit = _fresh()
    syncer.run()
    state["seen_ids"] = sorted({r["id"] for r in store} | {7})
    second = syncer.run(resume=False)
    assert second["written"] == 0
    assert second["skipped"] == 3


def t_metrics_keys():
    syncer, _store, _state, reg, _audit = _fresh()
    syncer.run()
    assert reg.data["sync.records_total"] == 7
    assert reg.data["sync.records_written"] == 3
    assert reg.data["sync.records_dead"] == 4
    assert reg.data.get("sync.records_skipped", 0) == 0


def t_audit_rows():
    syncer, _store, _state, _reg, audit_rows = _fresh()
    syncer.run()
    rows = [json.loads(r) for r in audit_rows]
    assert [r["batch"] for r in rows] == [1, 2, 3, 4]
    assert sum(r["written"] for r in rows) == 3
    assert sum(r["dead"] for r in rows) == 4


def t_resume_checkpoint():
    syncer, store, state, _reg, audit_rows = _fresh()
    first = syncer.run(max_batches=1)
    assert first["checkpoint"] == 1 and len(store) == 2
    second = syncer.run(resume=True)
    assert second["checkpoint"] == 4
    assert len(store) == 3
    assert all(r["batch"] >= 2 for r in (json.loads(x) for x in audit_rows[1:]))


def t_result_accounting():
    syncer, _store, _state, _reg, _audit = _fresh()
    out = syncer.run()
    assert out["written"] + out["skipped"] + out["dead"] == 7
    assert out["checkpoint"] == 4


def main():
    check("全链写出", "REQ-1", t_full_chain_write)  # covers: REQ-1
    check("转换缺省", "REQ-2", t_transform_defaults)  # covers: REQ-2
    check("死信拦截", "REQ-3", t_dead_gating)  # covers: REQ-3
    check("死信结构", "REQ-5", t_dead_structure)  # covers: REQ-5
    check("幂等跳过", "REQ-4", t_idempotent_skip)  # covers: REQ-4
    check("指标键", "REQ-6", t_metrics_keys)  # covers: REQ-6
    check("审计行", "REQ-7", t_audit_rows)  # covers: REQ-7
    check("断点续传", "REQ-8", t_resume_checkpoint)  # covers: REQ-8
    check("结果口径", "REQ-9", t_result_accounting)  # covers: REQ-9
    passed = sum(1 for _, _, ok, _ in CASES if ok)
    failed = len(CASES) - passed
    for name, req, ok, msg in CASES:
        print(("PASS" if ok else "FAIL"), req, name, msg)
    print(f"SUMMARY passed={passed} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
