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

- [x] 1.1 `replay_job.py --month YYYY-MM`：按 design.md D3 从 `data/path2/snapshot_manifest.json` 池按 group 分层种子抽 10 格 → `build_sandboxes.py --only` 增量沙箱就绪 → 经 `run_replay.py --arm baseline` 回放 → 对照冻结期望 → 按 `evaluation/reports/replay_template.md` 出报告（含抽样清单与池 manifest sha256）+ `alert.json`（按 design.md D1 schema）
- [x] 1.2 `tests/test_replay_job.py`：确定性 / 回归清单

## 2. 调度说明与文档

- [x] 2.1 `replay_schedule.md`：cron 行与安装说明（人工步骤）
- [x] 2.2 `docs/help/guides/ablation-protocol.md` 新增月度回放规则小节（抽样口径、回归判定与告警阈值、安装指引；内容对应设计稿 §6.2 第 3 条）——经 `/fenix-docs` 写作入口
