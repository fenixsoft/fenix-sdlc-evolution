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
- path: evaluation/README.md
  kind: modify
```

## 1. 对照脚本

- [x] 1.1 `reference_spec_compare.py`：读 `data/l2b/l2b_manifest.json` 按 D3 规则选 10 卡，两臂运行裸 implementer（复用 `evaluation/run_bare.py`，前置依赖 add-bare-agent-control-arm 落地），缺 `reference_spec.md` / 缺 fenix 产物的卡跳过标 null，聚合差值 + CI（复用 `bootstrap_ci.py`）
- [x] 1.2 `tests/test_reference_spec_compare.py`

## 2. 执行与报告

- [x] 2.1 运行 10 卡批次并出 `evaluation/reports/reference_spec_gold/reference_spec_gold_metrics.json` 与 `reference_spec_gold_report.md`
- [x] 2.2 经 `/fenix-docs` 写作入口修订 `docs/help/guides/ablation-protocol.md`：新增 §2.6 D 参考 SPEC 金标对照 小节（两臂口径、选卡规则、null 口径、差值与 CI 解读；章节号随修订时文档实际编号，不预先锚死）
- [x] 2.3 `evaluation/README.md` 模块表登记 `evaluation/reference_spec_compare.py`（模块职责 + 用法 + `reports/reference_spec_gold/` 目录约定）
