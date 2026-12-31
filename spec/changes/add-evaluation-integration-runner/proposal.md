## Why

第一次评估需要一条命令把 L1（归档重放）/ L2（需求卡）/ L3（扰动 gym）× 臂（baseline / bare_agent）串起来，并经度量 v3 + 诊断 + 自主级别聚合，产出 Core 4 + 自主五卡、产品层、护栏的报告与 MLflow 运行库。当前各组件各自为战（run_batch / l2_card_exec / run_fault_batch / aggregate_metrics / report_html / tracking），缺集成层与预算护栏。

设计稿：`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`（本 SPEC 对应其 §13.2 清单）。

## What Changes

- 新增 `evaluation/run_evaluation.py` + `evaluation/eval_config.yaml`：按层 / 臂 / 格数 / 预算上限声明一次评估；`--dry-run` 打印计划；执行后依次调用各层执行器 → aggregate_metrics（v3 + diagnostics + autonomy）→ report_html / report_index → tracking；写 `evaluation/reports/<eval_name>/`。
- 预算护栏：累计 `cost_usd` 超上限即停止后续格并标注 `budget_capped`。
- 集成冒烟：2 格 L1 + 2 卡 L2 + 1 格 L3 × 2 臂。

## Capabilities

### New Capabilities
- `evaluation-integration-runner`: 评测集集成运行器

### Modified Capabilities

（无既有能力的 spec 级需求变更。）

## Impact

- evaluation/
- evaluation/reports/
- tests/
- 运行成本：冒烟 ≈10 run

## Docs Impact

```yaml
impacted_docs:
  - docs/help/guides/ablation-protocol.md
knowledge_pages: []
```
