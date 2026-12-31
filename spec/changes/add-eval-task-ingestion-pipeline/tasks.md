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

## 验证修复（原地打回第 1 轮）

- [ ] 先复核失败有效性：逐条核对 `spec/changes/add-eval-task-ingestion-pipeline/verification-report.md` 中失败场景的期望断言（状态字面量/选择器/前置数据）与产品实际行为是否相符——断言与产品不符属场景缺陷，修场景文件；确属产品行为不符才修产品代码
- [ ] 按复核结论修复：场景缺陷改场景文件，真实产品 Bug 改产品代码
- [ ] 修复后重跑验证确认通过
- 派单失败指纹（受理比对基线）：ingest-deliverables-present=5862272b056b
- 修复申报探针义务（judge-repair-claim-gate）：product 修复申报前MUST 对被修场景做最小真机探针（针对修复后产物——重建/重载后实例或构建，不得对未加载修复的旧实例取证），并按 .fenix-run-result.json `verification.repair_probe` 字段（scenario_id/fingerprint/matches_dispatch）附探针签名与上述派单指纹的一致性标注；探针复现派单指纹不得申报成功（受理指纹门将拒收）
