## Why

设计稿 §6.2 第三层「回放不伤老行为」（SEAGym replay）：用当前 harness 重跑 3 个月前通过的 L1 格子，629 归档是天然回放池。

设计稿：`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`（本 SPEC 对应其 §13.2 清单）。

## What Changes

- `evaluation/replay_job.py`：按月种子分层抽 10 格 L1，以当前外科医生跑 baseline 臂，对照冻结期望 → 回归清单 → 报告 + 告警文件。
- `replay_schedule.md`：cron 行与人工安装说明（人工步骤）。

## Capabilities

### New Capabilities
- `monthly-replay`: 月度回放回归检测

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
