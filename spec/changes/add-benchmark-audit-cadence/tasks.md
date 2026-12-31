# Tasks: add-benchmark-audit-cadence — 基准腐化审计节律

## Deliverables

```yaml
- path: evaluation/benchmark_audit.py
  kind: new
- path: evaluation/reports/benchmark_audit_schema.json
  kind: new
- path: evaluation/reports/benchmark_audit_template.md
  kind: new
- path: tests/test_benchmark_audit.py
  kind: new
- path: evaluation/README.md
  kind: modify
- path: docs/help/guides/ablation-protocol.md
  kind: modify
```

## 1. 审计器

- [x] 1.1 `benchmark_audit.py`：可解性复验（抽样）/ 隐藏测试绿 / 镜像可构建 / 尺子有效 → 健康报告
- [x] 1.2 写 `evaluation/reports/benchmark_audit_schema.json` 与 `evaluation/reports/benchmark_audit_template.md`
- [x] 1.3 `tests/test_benchmark_audit.py`：覆盖 `specs/benchmark-audit/spec.md` 两场景的 fixture——（a）1 卡隐藏测试在参考实现上失败 → `action: repair` 且报告计数 +1；（b）30 卡中 4 卡需修复（≈13.3% > 10% 阈）→ `needs_attention: true`。fixture 可静态置于 `tests/fixtures/benchmark_audit/` 或程序化生成，卡结构对齐 `data/l2b/cards/*/card.yaml`（先例：tests/fixtures/metrics_v3）

## 2. 文档与登记

- [x] 2.1 经 `/fenix-docs` 写作入口修订 `docs/help/guides/ablation-protocol.md`：**新增**「§9 腐化审计节律」一节（季度节律、四类检查、抽样比例、阈值与 `needs_attention` 处置）；不改动既有 §8（人工步骤：卡质量复核，L2 路 B approve 门）
- [x] 2.2 `evaluation/README.md` 模块表登记 `benchmark_audit.py`，用法节登记季度审计命令与 `reports/benchmark_audit_*` 产物路径（先例：add-l2-featurebench-derivation 任务 4.3）
