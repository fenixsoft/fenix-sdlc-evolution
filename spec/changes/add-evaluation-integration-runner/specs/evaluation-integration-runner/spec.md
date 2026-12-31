## ADDED Requirements

### Requirement: 计划与执行
`run_evaluation.py --config <yaml> [--dry-run]` SHALL 解析配置、打印 / 执行各层各臂，并落 `eval_config_resolved.json`。

#### Scenario: dry-run
- **WHEN** 对 `evaluation/eval_config.yaml` 运行 --dry-run
- **THEN** 打印格 × 臂计划且不产生运行记录

### Requirement: 预算护栏
累计成本超上限 SHALL 停止后续格并标注。

#### Scenario: 超限停止
- **WHEN** fixture 配置 cap=0.01 且首格 cost_usd=0.02
- **THEN** 后续格 skipped 且报告含 `budget_capped: true`

### Requirement: 聚合与报告
执行后 SHALL 产出 v3 聚合、report.html、index 更新与 tracking 写入。

#### Scenario: 集成冒烟
- **WHEN** 对冒烟配置运行
- **THEN** `reports/<eval>/` 含 metrics.json（outcome_layer / product_layer / guardrails / diagnostics / autonomy_level，其中 autonomy_level 段在 derive-autonomy-level-metric 交付前为 null 占位，见 design D4）、report.html，index.html 含该批
