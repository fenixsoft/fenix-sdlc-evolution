## ADDED Requirements

### Requirement: 确定性抽样
同一月份重复运行 SHALL 抽到同一组格子（以同一池快照为前提；报告记录抽样清单与池 manifest sha256）。

#### Scenario: 可重复
- **WHEN** 同月运行两次
- **THEN** 格子集合相同

### Requirement: 回归检测
回放结果与冻结期望对照 SHALL 列出回归格。

#### Scenario: 回归清单
- **WHEN** fixture 中 1 格回归
- **THEN** 报告列出该格并写 alert.json
