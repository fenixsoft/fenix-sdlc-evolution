## Why

设计稿 §2.4 诊断层：Tokenomics 阶段归因、HarnessTax 组件成本、门命中率、flaky、oracle 强度分布、噪声底线——只解释不裁决，但缺了它们结果层的变动无法归因。

设计稿：`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`（本 SPEC 对应其 §13.2 清单）。

## What Changes

- 新增 `evaluation/diagnostics.py`：车道→阶段映射的 token 归因；按调用的 system prompt / 工具定义 / 累积上下文 token 拆分（从 run jsonl usage 事件）；门命中率（声明 lint / 完成度门 / 交付物门 / 零变更 / blocked-env）；flaky_rate；`oracle_strength_dist`（断言八分类简化版：弱 / 中 / 强）；批次噪声底线。
- `aggregate_metrics.py` 的 `diagnostics` 段接入。
- `run_batch.py` 的 `_archive_artifacts` 增沙箱 run jsonl 转录归档（`<run>.artifacts/runs/`），补诊断层的 per-run usage 事件输入面。

## Capabilities

### New Capabilities
- `diagnostics-aggregation: 诊断层聚合与阶段成本归因

### Modified Capabilities

（无既有能力的 spec 级需求变更。）

## Impact

- evaluation/aggregate_metrics.py
- evaluation/run_batch.py
- docs/help/reference/metrics-dictionary.md
- tests/

## Docs Impact

```yaml
impacted_docs:
  - docs/help/reference/metrics-dictionary.md
knowledge_pages: []
```
