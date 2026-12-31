## Why

SWE-bench Pro V2：731 任务中 480 需修复/退役。评测集需季度审计：可解性复验、隐藏测试在参考实现上仍全绿、镜像可构建、尺子有效。

设计稿：`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`（本 SPEC 对应其 §13.2 清单）。

## What Changes

- `evaluation/benchmark_audit.py`：四类检查 + 抽样可解性（独立 agent 从文本解题）→ 健康报告（退役 / 修复计数，阈值告警）。
- schema 与模板。

## Capabilities

### New Capabilities
- `benchmark-audit`：基准腐化审计节律

### Modified Capabilities

（无既有能力的 spec 级需求变更。）

## Impact

- evaluation/
- evaluation/reports/

## Docs Impact

```yaml
impacted_docs:
  - docs/help/guides/ablation-protocol.md
knowledge_pages: []
```
