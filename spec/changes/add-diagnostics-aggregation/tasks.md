# Tasks: add-diagnostics-aggregation — 诊断层聚合与阶段成本归因

## Deliverables

```yaml
- path: evaluation/diagnostics.py
  kind: new
- path: evaluation/aggregate_metrics.py
  kind: modify
- path: tests/test_diagnostics.py
  kind: new
- path: docs/help/reference/metrics-dictionary.md
  kind: modify
```

## 1. 诊断模块

- [ ] 1.1 `diagnostics.py`：阶段归因 / 组件成本 / 门命中率 / flaky / oracle 三档分布 / 噪声底线
- [ ] 1.2 接入 `aggregate_metrics.py` diagnostics 段，缺输入为 null

## 2. 测试与字典

- [ ] 2.1 `tests/test_diagnostics.py`：和等于总 / 分类 / 命中率 / null 口径
- [ ] 2.2 度量字典登记诊断字段
