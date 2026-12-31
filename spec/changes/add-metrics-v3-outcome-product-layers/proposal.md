## Why

评测集设计稿（docs/research/2026-12-31-auto-research-loop-eval-set-design.md §2）把度量模型从四个举例维度改为业界框架驱动的三层模型（结果层 / 产品层 / 诊断层 + 护栏），但 `evaluation/aggregate_metrics.py` 与度量字典 v2.1 只覆盖 P0 消融字段（first_pass_rate、保持率、rounds、tokens 等）。没有结果层字段，Dashbroad/报告无法按 DX Core 4 + 自主性口径呈现 fenix 的研发质量；没有 `handoff_*` 代理，「有效性」维度不可测；没有护栏字段，Goodhart 绊线无处落地。此外 fenix-harness 已有 600+ 归档 SPEC，可零新实验成本回填出第一份业界口径的基线。

设计稿：`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`（本 SPEC 对应其 §13.2 清单）。

## What Changes

- 新增 `evaluation/metrics_v3.py`：结果层可算字段（lead_time、rework_rate、defect_ratio、innovation_ratio、autonomous_completion_rate、flow_*）、交接质量四代理 `handoff_actionability/fidelity/clarity/efficiency` 与几何平均 `handoff_overall`（设计稿 §2.6.4 B）、护栏字段 `pseudo_fix_rate` / `misfix_rate`。
- `aggregate_metrics.py` 输出增 `outcome_layer` / `product_layer`（schema 占位，P1 接通）/ `guardrails` / `diagnostics` 四段，v2.1 字段原样保留；任何缺口输出 null，禁止 0 伪装。
- 新增 `evaluation/backfill_archive.py`：对 fenix-harness 检出的 `spec/archive/` + STATE/告警快照离线回填结果层字段，产出 `evaluation/reports/archive_backfill/{metrics.json,report.md}`。
- 度量字典升 v3：登记新字段口径、来源与状态；产品层字段标「P1 接通」。

## Capabilities

### New Capabilities
- `metrics-v3`: 度量字典 v3 与结果产品层指标

### Modified Capabilities

（无既有能力的 spec 级需求变更。）

## Impact

- evaluation/aggregate_metrics.py（聚合器入口）
- docs/help/reference/metrics-dictionary.md
- tests/（新增 pytest 契约）
- 只读外部输入：`--fenixd-root` 指向的 fenix-harness 检出（回填时）

## Docs Impact

```yaml
impacted_docs:
  - docs/help/reference/metrics-dictionary.md
knowledge_pages: []
```
