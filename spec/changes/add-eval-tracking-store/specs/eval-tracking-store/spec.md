## ADDED Requirements

### Requirement: 运行写入
`tracking.log_run(record)` SHALL 写入一条 MLflow run，params 与 metrics 如上。

#### Scenario: 可查询
- **WHEN** 对一条 fixture 记录 log 后按 run_id 查询
- **THEN** 返回 run 的 params.arm 与 metrics.tokens 相符

### Requirement: 幂等
同一 run_id 重复 log SHALL 不产生第二条 run。

#### Scenario: 重复 log
- **WHEN** 对同一记录调用两次
- **THEN** tracking 中该 run_id 仅一条

### Requirement: fail-open
MLflow 不可用时 SHALL 只记 WARNING。

#### Scenario: 存储不可写
- **WHEN** tracking-uri 指向不可写路径
- **THEN** log_run 返回 False，run_batch 继续
