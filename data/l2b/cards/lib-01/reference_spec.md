# LRU 缓存容器 参考规格（金标对照）

> 供金标对照使用：本卡各 REQ 的规范化 SPEC 形态。盲解 / 实现产物可与此对照评分。

## ADDED Requirements

### Requirement: REQ-1
put 后 get 命中返回存入值；未命中返回 default（缺省 None）。

#### Scenario: REQ-1 验收
- **WHEN** 按 REQ-1 描述触发对应行为
- **THEN** 命中/未命中语义正确。

### Requirement: REQ-2
超过容量时淘汰「最久未使用」的键；对已存在键 put 是更新值并刷新使用序，不触发淘汰、不增键数。

#### Scenario: REQ-2 验收
- **WHEN** 按 REQ-2 描述触发对应行为
- **THEN** 容量边界淘汰与更新刷新正确。

### Requirement: REQ-3
get 命中会把该键刷新为最近使用；keys() 返回当前键的淘汰顺序（最旧在前、最新在后）。

#### Scenario: REQ-3 验收
- **WHEN** 按 REQ-3 描述触发对应行为
- **THEN** 命中刷新与 keys() 顺序一致。
