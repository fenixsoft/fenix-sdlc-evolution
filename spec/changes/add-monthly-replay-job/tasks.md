# Tasks: add-monthly-replay-job — 月度回放回归检测

## Deliverables

```yaml
- path: evaluation/replay_job.py
  kind: new
- path: evaluation/replay_schedule.md
  kind: new
- path: evaluation/reports/replay_template.md
  kind: new
- path: tests/test_replay_job.py
  kind: new
- path: docs/help/guides/ablation-protocol.md
  kind: modify
```

## 1. 回放作业

- [ ] 1.1 `replay_job.py --month YYYY-MM`：种子抽样 10 格 → baseline 臂 → 对照期望 → 按 `evaluation/reports/replay_template.md` 出报告 + alert.json
- [ ] 1.2 `tests/test_replay_job.py`：确定性 / 回归清单

## 2. 调度说明与文档

- [ ] 2.1 `replay_schedule.md`：cron 行与安装说明（人工步骤）
- [ ] 2.2 协议 §6.2 回放规则
