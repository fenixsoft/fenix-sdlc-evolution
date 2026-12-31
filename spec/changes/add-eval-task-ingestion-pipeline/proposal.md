## Why

设计稿 C5 可生长：评测集必须能低成本长出新任务，否则半年后被进化循环「吃光」。SWE-bench Live 式活更新。

设计稿：`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`（本 SPEC 对应其 §13.2 清单）。

## What Changes

- `evaluation/ingest.py`：源 = fenix-harness 归档（→ L1 候选：有冻结场景 + 引擎报告，标时代风险）、FeatureBench 派生（→ L2-A）；幂等；季度刷新；退役标记。
- `ingest_config.yaml`；最近一次运行摘要落 `evaluation/reports/ingestion/last_run.json`。

## Capabilities

### New Capabilities
- `task-ingestion`: 评测任务自动摄入管线

### Modified Capabilities

（无既有能力的 spec 级需求变更。）

## Impact

- evaluation/
- data/l1/ 候选清单
- evaluation/reports/ingestion/

## Docs Impact

```yaml
impacted_docs:
  - docs/help/guides/ablation-protocol.md
knowledge_pages: []
```
