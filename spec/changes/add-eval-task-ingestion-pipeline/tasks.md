# Tasks: add-eval-task-ingestion-pipeline — 评测任务自动摄入管线

## Deliverables

```yaml
- path: evaluation/ingest.py
  kind: new
- path: evaluation/ingest_config.yaml
  kind: new
- path: evaluation/reports/ingestion/last_run.json
  kind: new
- path: data/l1/l1_candidates.json
  kind: new
- path: tests/test_ingest.py
  kind: new
- path: tests/fixtures/ingest_archive/2026-03-01-sample-a/.spec.yaml
  kind: new
- path: tests/fixtures/ingest_archive/2026-03-01-sample-a/specs/demo-cap/spec.md
  kind: new
- path: tests/fixtures/ingest_archive/2026-03-01-sample-a/engine_report.json
  kind: new
- path: tests/fixtures/ingest_archive/2026-02-01-sample-b/.spec.yaml
  kind: new
- path: tests/fixtures/ingest_l2a/l2a_manifest.json
  kind: new
- path: evaluation/README.md
  kind: modify
- path: docs/help/guides/ablation-protocol.md
  kind: modify
```

## 1. 摄入管线

- [x] 1.1 `ingest.py`：archive 源（→ L1 候选，候选落 `data/l1/l1_candidates.json`）与 l2a 源（读 `data/l2a/l2a_manifest.json` 现成清单，不现场重派生）；幂等键 = spec 名 + 患者提交
- [x] 1.2 `ingest_config.yaml`（含 `refresh_cadence_days` 季度刷新配置）与 `reports/ingestion/last_run.json` 摘要（逐源 scanned/candidates/skipped 计数 + `skipped_by_reason` 分类）
- [x] 1.3 退役标记：读 `ingest_config.yaml` 配置的 benchmark_audit 报告路径对候选打 `retired` 标记；报告缺失时退役阶段跳过并计 `audit_unavailable`（design D5）

## 2. 测试与文档

- [x] 2.1 `tests/test_ingest.py`：候选 / 幂等 / 跳过计数 / 退役标记
- [x] 2.2 经 `/fenix-docs` 写作入口修订 `docs/help/guides/ablation-protocol.md`：新增「任务摄入与退役」（P3 持续项）小节（摄入源、幂等键、季度刷新、退役规则；章节号随修订时文档实际编号，不预先锚死）
- [x] 2.3 `evaluation/README.md` 模块表登记 `evaluation/ingest.py`（用法 + `data/l1/` 候选清单布局）
