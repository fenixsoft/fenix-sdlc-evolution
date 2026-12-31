## ADDED Requirements

### Requirement: 归档扫描
`ingest.py --source archive --fenixd-root <path>` SHALL 产出 L1 候选清单并标时代风险。

#### Scenario: 候选产出
- **WHEN** 对 fixture 归档（3 条，1 条缺报告）
- **THEN** 候选 2 条，`skipped: 1` 且每条含 era_flags

### Requirement: 幂等
重复运行 SHALL 不产生重复候选。

#### Scenario: 幂等
- **WHEN** 同源运行两次
- **THEN** 候选 ID 集合相同
