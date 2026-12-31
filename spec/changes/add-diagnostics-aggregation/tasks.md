# Tasks: add-diagnostics-aggregation — 诊断层聚合与阶段成本归因

## Deliverables

```yaml
- path: evaluation/diagnostics.py
  kind: new
- path: evaluation/aggregate_metrics.py
  kind: modify
- path: evaluation/run_batch.py
  kind: modify
- path: tests/test_diagnostics.py
  kind: new
- path: docs/help/reference/metrics-dictionary.md
  kind: modify
```

## 1. 诊断模块

- [x] 1.1 `diagnostics.py`：阶段归因 / 组件成本 / 门命中率 / flaky / oracle 三档分布 / 噪声底线
- [x] 1.2 接入 `aggregate_metrics.py` diagnostics 段，缺输入为 null
- [x] 1.3 `run_batch.py` `_archive_artifacts` 增沙箱 run jsonl 转录归档（sandbox `.fenix/runs/*.jsonl` 尾部 → `<run>.artifacts/runs/`），补诊断层 per-run usage 事件输入面；归档为纯增量，不影响既有产物消费方

## 2. 测试与字典

- [ ] 2.1 `tests/test_diagnostics.py`：和等于总 / 分类 / 命中率 / null 口径 / 转录在场与缺席两态
- [ ] 2.2 经 `/fenix-docs` 写作入口更新度量字典：登记诊断字段口径、来源与状态（对齐 add-metrics-v3 度量字典 v3 的登记方式）
