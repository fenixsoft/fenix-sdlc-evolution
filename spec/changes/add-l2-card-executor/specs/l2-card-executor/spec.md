## ADDED Requirements

### Requirement: 端到端执行
`l2_card_exec.py --card <id> --arm fenix` SHALL 产出运行记录（字段命名对齐 l2b_validate 输出），含 hidden_passed / nfr_pass / tokens / wallclock / rounds / 终态。

#### Scenario: fixture 卡运行
- **WHEN** 对 `tests/fixtures/l2b_card_mini/` 的卡运行 fenix 臂
- **THEN** 记录 `hidden_passed` 为 true/false 且 `status_source = l2b_validate`

### Requirement: 两臂可比
同一张卡的 fenix 与 bare_agent 记录 SHALL 字段同构。

#### Scenario: 同 schema
- **WHEN** 对同一 fixture 卡分别运行两臂
- **THEN** 两记录键集合一致，`arm` 分别为 fenix / bare_agent

### Requirement: 批量接入
`run_batch.py --layer l2b` SHALL 按卡清单分派两臂并写记录。

#### Scenario: 冒烟
- **WHEN** 对 2 张 fixture 卡运行
- **THEN** 产生 4 条记录与 `evaluation/reports/l2b_exec_smoke/l2b_exec_smoke_report.md`
