# Tasks: derive-autonomy-level-metric — 自主级别派生指标

## Deliverables

```yaml
- path: evaluation/autonomy_level.py
  kind: new
- path: evaluation/aggregate_metrics.py
  kind: modify
- path: tests/test_autonomy_level.py
  kind: new
- path: docs/help/reference/metrics-dictionary.md
  kind: modify
```

## 1. 派生模块

- [ ] 1.1 `autonomy_level.py`：读 STATE / alerts / 审批记录 → 触点 → 级别 + 证据；A3/A4 证据从 reports/ 存在性读取
- [ ] 1.2 接入聚合器 outcome_layer（含项目级分布）

## 2. 测试与字典

- [ ] 2.1 `tests/test_autonomy_level.py`：A1 / A2 / 不越级
- [ ] 2.2 度量字典登记字段
