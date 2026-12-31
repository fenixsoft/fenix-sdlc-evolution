# 重试与指标编织 参考规格（金标对照）

> 供金标对照使用：本卡各 REQ 的规范化 SPEC 形态。盲解 / 实现产物可与此对照评分。

## ADDED Requirements

### Requirement: REQ-1
成功路径：fn 结果原样返回；calls 与 success 各 +1。

#### Scenario: REQ-1 验收
- **WHEN** 按 REQ-1 描述触发对应行为
- **THEN** 返回值与两计数正确。

### Requirement: REQ-2
重试路径：先抛后成功 → calls +2、retries +1、success +1，且注入 sleep 收到尝试序号 1。

#### Scenario: REQ-2 验收
- **WHEN** 按 REQ-2 描述触发对应行为
- **THEN** 重试计数与退避序号正确。

### Requirement: REQ-3
耗尽路径：连续 attempts 次失败 → calls 累加 attempts、failures +1，抛 `RetryError`（name 与 attempts 属性正确）；无中间 success。

#### Scenario: REQ-3 验收
- **WHEN** 按 REQ-3 描述触发对应行为
- **THEN** 耗尽计数与异常属性正确。
