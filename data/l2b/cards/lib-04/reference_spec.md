# TTL 缓存容器 参考规格（金标对照）

> 供金标对照使用：本卡各 REQ 的规范化 SPEC 形态。盲解 / 实现产物可与此对照评分。

## ADDED Requirements

### Requirement: REQ-1
put 后在 ttl 内 get 命中返回值；时钟推进超 ttl 后 get 返回 default（缺省 None）且不计入命中。

#### Scenario: REQ-1 验收
- **WHEN** 按 REQ-1 描述触发对应行为
- **THEN** 存活命中与过期未命中语义正确。

### Requirement: REQ-2
对同一键 put 是覆盖值并重置其过期时间（以最新 put 的时刻起算）。

#### Scenario: REQ-2 验收
- **WHEN** 按 REQ-2 描述触发对应行为
- **THEN** 覆盖重置过期时刻。

### Requirement: REQ-3
命中统计：get 命中 hits+1，未命中（含已过期）misses+1，两计数器只增不减。

#### Scenario: REQ-3 验收
- **WHEN** 按 REQ-3 描述触发对应行为
- **THEN** 计数器口径正确且单调。

### Requirement: REQ-4
容量上限：先清理已过期项，仍超容量时按「最早插入」淘汰存活项。

#### Scenario: REQ-4 验收
- **WHEN** 按 REQ-4 描述触发对应行为
- **THEN** 先清过期再 FIFO 淘汰。

### Requirement: REQ-5
purge() 显式清除全部已过期项并返回清除数量；未过期项不受影响。

#### Scenario: REQ-5 验收
- **WHEN** 按 REQ-5 描述触发对应行为
- **THEN** purge 返回值与影响面正确。

### Requirement: REQ-6
remaining_ttl(key)：存活项返回「过期时刻 − 当前时刻」秒数；不存在或已过期返回 0。

#### Scenario: REQ-6 验收
- **WHEN** 按 REQ-6 描述触发对应行为
- **THEN** 剩余寿命口径正确。
