# Tasks: add-context-disturbance-layer — 上下文扰动层与代理验证

## Deliverables

```yaml
- path: evaluation/faults/context_defects.py
  kind: new
- path: evaluation/faults/context_batch.py
  kind: new
- path: evaluation/reports/context_layer_prereg.yaml
  kind: new
- path: evaluation/reports/context_layer_p1/metrics.json
  kind: new
- path: evaluation/reports/context_layer_p1/context_layer_p1_report.md
  kind: new
- path: tests/test_context_defects.py
  kind: new
- path: docs/help/guides/ablation-protocol.md
  kind: modify
- path: evaluation/README.md
  kind: modify
```

## 1. 缺陷注入器

- [x] 1.1 `context_defects.py`：五类缺陷的注入函数与机械检出函数
- [x] 1.2 `tests/test_context_defects.py` 对 fixture 沙箱验证五类注入与检出

## 2. 预注册与批运行

- [x] 2.1 写 `reports/context_layer_prereg.yaml`（每类预期方向 + 10 格固定清单与选取规则）并先于运行提交
- [x] 2.2 `context_batch.py`：5 类 × 10 格 × {clean, injected}，复用 fault gym 运行器，聚合 Δ 与 CI 写入 `context_layer_p1/metrics.json`（沿用 `reports/<批次>/` 报告包约定，供 `report_index.py` 收录），记录 defect_consumed

## 3. 执行与报告

- [x] 3.1 运行 100 run 批次（预算不足时按类分批）
- [x] 3.2 `context_layer_p1_report.md` 给出每类 proxy_validated 结论与依据

## 4. 文档

- [x] 4.1 经 `/fenix-docs` 修订协议文档 `docs/help/guides/ablation-protocol.md`：§2.6.5 C 与 §4 L3 上下文扰动层
- [x] 4.2 `evaluation/README.md` 模块表登记 `context_defects.py` / `context_batch.py` 与 `reports/context_layer_p1/` 报告包约定
