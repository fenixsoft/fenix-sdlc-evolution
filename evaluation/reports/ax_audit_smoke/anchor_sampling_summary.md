# AX 审计分层抽样摘要

- fenixd 根：`/mnt/docker-nvme/root/fenix-sdlc-evolution`｜seed：42｜请求 / 实抽：30 / 30（层内现量 98）
- 生成时间：2026-12-31T13:50:21Z

| 车道 | 任务族 | 层内现量 | 抽取 |
|---|---|---|---|
| implementer | disturbance_gym | 3 | 1 |
| implementer | experiment_arms | 8 | 1 |
| implementer | gate_replay | 3 | 1 |
| implementer | metrics_diagnostics | 4 | 1 |
| implementer | other | 3 | 1 |
| implementer | reporting | 1 | 1 |
| implementer | task_source | 6 | 1 |
| planner-plan | disturbance_gym | 2 | 1 |
| planner-plan | experiment_arms | 4 | 1 |
| planner-plan | gate_replay | 3 | 1 |
| planner-plan | metrics_diagnostics | 2 | 1 |
| planner-plan | other | 2 | 1 |
| planner-plan | reporting | 2 | 1 |
| planner-plan | task_source | 5 | 1 |
| planner-judge | disturbance_gym | 3 | 1 |
| planner-judge | experiment_arms | 6 | 1 |
| planner-judge | gate_replay | 3 | 1 |
| planner-judge | metrics_diagnostics | 3 | 1 |
| planner-judge | other | 1 | 1 |
| planner-judge | reporting | 1 | 1 |
| planner-judge | task_source | 6 | 1 |
| spec-review | disturbance_gym | 2 | 1 |
| spec-review | experiment_arms | 4 | 1 |
| spec-review | gate_replay | 3 | 1 |
| spec-review | metrics_diagnostics | 5 | 1 |
| spec-review | other | 3 | 1 |
| spec-review | reporting | 1 | 1 |
| spec-review | task_source | 5 | 1 |
| code-fix | disturbance_gym | 1 | 1 |
| code-fix | experiment_arms | 1 | 1 |
| code-fix | gate_replay | 1 | 0 |
| code-fix | task_source | 1 | 0 |
| evolution | other | 0 | 0 |

**空层（显式标 0，design D4）**：
- `evolution`：0 条——空层：该车道无既有转录，登记 0 条待积累后补抽
