# 开关 × 缓存 × 降级编织 参考规格（金标对照）

> 供金标对照使用：本卡各 REQ 的规范化 SPEC 形态。盲解 / 实现产物可与此对照评分。

## ADDED Requirements

### Requirement: REQ-1
开关关闭（flags 缺键或 False）→ 返回 None（降级）、`feature.<key>.degraded` +1，loader 与缓存均不被触碰。

#### Scenario: REQ-1 验收
- **WHEN** 按 REQ-1 描述触发对应行为
- **THEN** 降级路径零回源。

### Requirement: REQ-2
开关开启且缓存命中 → 返回缓存值、`hit` +1，loader 不被调用。

#### Scenario: REQ-2 验收
- **WHEN** 按 REQ-2 描述触发对应行为
- **THEN** 命中短路回源。

### Requirement: REQ-3
未命中 → `miss` +1、loader(key) 加载、写入缓存后返回值。

#### Scenario: REQ-3 验收
- **WHEN** 按 REQ-3 描述触发对应行为
- **THEN** 未命中回填缓存。

### Requirement: REQ-4
loader 抛异常 → 返回 None（降级）、`loader_error` +1，异常不上抛、缓存不写入。

#### Scenario: REQ-4 验收
- **WHEN** 按 REQ-4 描述触发对应行为
- **THEN** 回源异常静默降级。

### Requirement: REQ-5
get_many(keys)：结果为 dict；重复键去重，每键只走一次完整路径（loader 对每键至多调用一次）。

#### Scenario: REQ-5 验收
- **WHEN** 按 REQ-5 描述触发对应行为
- **THEN** 批量去重且单次回源。

### Requirement: REQ-6
snapshot() 返回 `{"flags": flags 的拷贝, "cache_size": len(cache)}`，修改快照不影响门面内部状态。

#### Scenario: REQ-6 验收
- **WHEN** 按 REQ-6 描述触发对应行为
- **THEN** 快照隔离。
