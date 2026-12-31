## ADDED Requirements

### Requirement: 运行写入
`tracking.log_run(record)` SHALL 写入一条 MLflow run。params 取 record 顶层标量字段：spec / arm / harness_sha / config_sha256 / patch_sha256 / model_routing / surgeon_commit；metrics 取全部数值字段，嵌套对象展平为点路径键（如 `tokens.in` / `tokens.out`）；值为 null 的键（params 与 metrics 同口径）跳过并计入 skipped。

#### Scenario: 可查询
- **WHEN** 对一条 fixture 记录 log 后按 run_id 查询
- **THEN** 返回 run 的 params.arm 与 metrics 的 tokens.in 相符

### Requirement: 幂等
同一 run_id 重复 log SHALL 不产生第二条 run（run_id 取 record 顶层 `run_id` 字段，即 `run_replay.py` 生成的记录文件名去扩展名）。

#### Scenario: 重复 log
- **WHEN** 对同一记录调用两次
- **THEN** tracking 中该 run_id 仅一条

### Requirement: fail-open
MLflow 不可用时 SHALL 只记 WARNING。

#### Scenario: 存储不可写
- **WHEN** tracking-uri 指向不可写路径
- **THEN** log_run 返回 False，run_batch 继续
