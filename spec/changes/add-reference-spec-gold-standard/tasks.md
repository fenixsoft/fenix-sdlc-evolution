# Tasks: add-reference-spec-gold-standard — 参考 SPEC 金标对照实验

## Deliverables

```yaml
- path: evaluation/reference_spec_compare.py
  kind: new
- path: evaluation/reports/reference_spec_gold/reference_spec_gold_metrics.json
  kind: new
- path: evaluation/reports/reference_spec_gold/reference_spec_gold_report.md
  kind: new
- path: tests/test_reference_spec_compare.py
  kind: new
- path: docs/help/guides/ablation-protocol.md
  kind: modify
```

## 1. 对照脚本

- [ ] 1.1 `reference_spec_compare.py`：读 manifest 选 10 卡，两臂运行裸 implementer（复用 run_bare），聚合差值 + CI
- [ ] 1.2 `tests/test_reference_spec_compare.py`

## 2. 执行与报告

- [ ] 2.1 运行 10 卡批次并出 `evaluation/reports/reference_spec_gold/reference_spec_gold_metrics.json` 与 `reference_spec_gold_report.md`
- [ ] 2.2 协议 §2.6 D 小节
