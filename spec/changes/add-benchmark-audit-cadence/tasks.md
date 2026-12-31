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
- path: docs/help/guides/ablation-protocol.md
  kind: modify
```

## 1. 审计器

- [ ] 1.1 `benchmark_audit.py`：可解性复验（抽样）/ 隐藏测试绿 / 镜像可构建 / 尺子有效 → 健康报告
- [ ] 1.2 写 `evaluation/reports/benchmark_audit_schema.json` 与 `evaluation/reports/benchmark_audit_template.md`
- [ ] 1.3 `tests/test_benchmark_audit.py`

## 2. 文档

- [ ] 2.1 协议 §8 腐化审计节律
