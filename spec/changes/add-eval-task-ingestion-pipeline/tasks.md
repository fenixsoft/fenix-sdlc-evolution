# Tasks: add-eval-task-ingestion-pipeline — 评测任务自动摄入管线

## Deliverables

```yaml
- path: evaluation/ingest.py
  kind: new
- path: evaluation/ingest_config.yaml
  kind: new
- path: evaluation/reports/ingestion/last_run.json
  kind: new
- path: tests/test_ingest.py
  kind: new
- path: docs/help/guides/ablation-protocol.md
  kind: modify
```

## 1. 摄入管线

- [ ] 1.1 `ingest.py`：archive 源（→ L1 候选）与 l2a 源（调用 l2_derive）；幂等键 = spec 名 + 患者提交
- [ ] 1.2 `ingest_config.yaml` 与 `reports/ingestion/last_run.json` 摘要

## 2. 测试与文档

- [ ] 2.1 `tests/test_ingest.py`：候选 / 幂等 / 跳过计数
- [ ] 2.2 协议 §10 P3 摄入与退役规则
