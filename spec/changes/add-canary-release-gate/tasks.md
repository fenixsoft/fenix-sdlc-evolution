# Tasks: add-canary-release-gate — 金丝雀集与发布门

## Deliverables

```yaml
- path: evaluation/canary.py
  kind: new
- path: evaluation/release_gate.py
  kind: new
- path: evaluation/canary/set.json
  kind: new
- path: evaluation/reports/release_gate_schema.json
  kind: new
- path: tests/test_canary.py
  kind: new
- path: tests/test_release_gate.py
  kind: new
- path: docs/help/guides/ablation-protocol.md
  kind: modify
```

## 1. 金丝雀管理

- [ ] 1.1 `canary.py sample|rotate|release`：分层抽样、季度轮换、轮出标记；set.json 只含 ID 与哈希
- [ ] 1.2 `tests/test_canary.py`

## 2. 发布门

- [ ] 2.1 `release_gate.py`：读金丝雀 / replay / L0 结果 → 按噪声带与阈值判 pass/fail，fail-closed
- [ ] 2.2 `release_gate_schema.json` 与 `tests/test_release_gate.py`

## 3. 文档

- [ ] 3.1 协议 §4 L4 与 §10 发布门
