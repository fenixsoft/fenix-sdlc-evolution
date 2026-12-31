## ADDED Requirements

### Requirement: 腐化检出
审计 SHALL 对隐藏测试损坏的任务标 repair。

#### Scenario: 损坏检出
- **WHEN** fixture 1 卡隐藏测试在参考上失败
- **THEN** 该卡 `action: repair` 且报告计数 +1

### Requirement: 阈值
退役/修复比例超阈 SHALL 标 needs_attention。

#### Scenario: 阈值触发
- **WHEN** fixture 30 卡中 4 卡需修复
- **THEN** `needs_attention: true`
