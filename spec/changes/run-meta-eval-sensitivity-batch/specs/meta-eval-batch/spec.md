## ADDED Requirements

### Requirement: 预注册
`preregister.yaml` SHALL 在任何运行前提交，含每臂的预期方向、目标指标与最小效应。

#### Scenario: 预注册先于运行
- **WHEN** 检查 git 历史
- **THEN** preregister.yaml 提交时间早于任一 `runs/*.meta_eval.*.json` 的 recorded_at

### Requirement: 臂生效性
每个坏变体臂 SHALL 通过冒烟探针证明目标机制确被关闭。

#### Scenario: 探针记录
- **WHEN** 每臂冒烟 1 格
- **THEN** `evaluation/reports/meta_eval_p0/arm_probe.json` 每臂 `mechanism_disabled: true` 或明确失败原因

### Requirement: 报告
报告 SHALL 给出预注册方向 × 实测效应表（含 CI），并标记每格 verdict 是否可判定。

#### Scenario: 报告字段
- **WHEN** 批次完成
- **THEN** `meta_eval_p0_report.md` 含 7 臂 × 指标的 Δ 与 95% CI；`meta_eval_p0_metrics.json` 含同结构数据
