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
- path: evaluation/report_html.py
  kind: modify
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
- [ ] 2.3 `report_html.py` 发布门面板：读最新门报告渲染 v3 区块，缺口显「—」（沿协议 §5.4 口径纪律；设计稿 §13.4.6 观测面增量随本 SPEC 交付）

## 3. 文档

- [ ] 3.1 经 `/fenix-docs` 写作入口修订 `docs/help/guides/ablation-protocol.md`：§4 判定新增「L4 私有金丝雀」小节（分层抽样、季度轮换 1/3、ID/哈希防火墙纪律）与新增发布门小节（门判定口径、fail-closed 语义、报告落位；章节号随修订时文档实际编号，不预先锚死）
