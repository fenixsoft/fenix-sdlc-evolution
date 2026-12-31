# 进程内事件总线 参考规格（金标对照）

> 供金标对照使用：本卡各 REQ 的规范化 SPEC 形态。盲解 / 实现产物可与此对照评分。

## ADDED Requirements

### Requirement: REQ-1
subscribe 返回退订句柄；调用后该订阅不再收到后续 publish（已排队的同步派发无排队语义）。

#### Scenario: REQ-1 验收
- **WHEN** 按 REQ-1 描述触发对应行为
- **THEN** 退订后零触达。

### Requirement: REQ-2
通配符：pattern `app.*` 收到 `app.start`、`app.stop`，不匹配 `app.start.late`；精确 pattern 只匹配同名字符串。

#### Scenario: REQ-2 验收
- **WHEN** 按 REQ-2 描述触发对应行为
- **THEN** 单段通配匹配边界正确。

### Requirement: REQ-3
publish 返回 `(delivered, errors)`：delivered = 本次实际收到并成功执行的 handler 次数；errors = 抛异常的 handler 次数。

#### Scenario: REQ-3 验收
- **WHEN** 按 REQ-3 描述触发对应行为
- **THEN** 返回二元组口径正确。

### Requirement: REQ-4
错误隔离：某 handler 抛异常时其余 handler 仍被调用，publish 自身不抛。

#### Scenario: REQ-4 验收
- **WHEN** 按 REQ-4 描述触发对应行为
- **THEN** 异常被隔离且计数。

### Requirement: REQ-5
once=True 的订阅在首次收到后自动退订，之后不再收到。

#### Scenario: REQ-5 验收
- **WHEN** 按 REQ-5 描述触发对应行为
- **THEN** once 只收一次。

### Requirement: REQ-6
priority 数值大的 handler 先收到（同优先级按订阅顺序）。

#### Scenario: REQ-6 验收
- **WHEN** 按 REQ-6 描述触发对应行为
- **THEN** 优先级顺序正确。

### Requirement: REQ-7
无任何订阅者命中的 publish 把 `(topic, payload)` 追加到 `dead_letters` 列表；有订阅者时不清空、不追加。

#### Scenario: REQ-7 验收
- **WHEN** 按 REQ-7 描述触发对应行为
- **THEN** 死信进出正确。

### Requirement: REQ-8
同一 handler 对同一 pattern 重复 subscribe 幂等（只生效一份，一次 publish 只收一次；重复 subscribe 返回的句柄均可退订）。

#### Scenario: REQ-8 验收
- **WHEN** 按 REQ-8 描述触发对应行为
- **THEN** 重复订阅幂等。

### Requirement: REQ-9
stats()：published = publish 调用次数；delivered / errors = 累计成功 / 失败派发次数（once 与通配都计入）。

#### Scenario: REQ-9 验收
- **WHEN** 按 REQ-9 描述触发对应行为
- **THEN** 三个计数累计正确。
