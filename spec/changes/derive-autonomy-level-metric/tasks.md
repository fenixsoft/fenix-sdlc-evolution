# Tasks: derive-autonomy-level-metric — 自主级别派生指标

## Deliverables

```yaml
- path: evaluation/autonomy_level.py
  kind: new
- path: evaluation/aggregate_metrics.py
  kind: modify
- path: evaluation/metrics_v3.py
  kind: modify
- path: tests/test_autonomy_level.py
  kind: new
- path: docs/help/reference/metrics-dictionary.md
  kind: modify
```

## 1. 派生模块

- [x] 1.1 `autonomy_level.py`：读 STATE / alerts / 审批记录 → 触点 → 级别 + 证据；A3/A4 证据从 reports/ 存在性读取
- [x] 1.2 接入聚合器：`metrics_v3.py` 的 v3_sections/outcome_layer 并入 `autonomy_level` 与项目级分布（分布含按级别计数与缺证据类型计数）；`aggregate_metrics.py` 装载 admin_alerts（`load_admin_alerts`）并传入 v3_sections

## 2. 测试与字典

- [x] 2.1 `tests/test_autonomy_level.py`：A1 / A2 / 不越级
- [x] 2.2 经 `/fenix-docs` 写作入口在度量字典登记字段（口径 / 来源 / 状态；注明触点含审批、与 autonomous_completion_rate 的口径差异）
