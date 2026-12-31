# 配置驱动的日志组件 参考规格（金标对照）

> 供金标对照使用：本卡各 REQ 的规范化 SPEC 形态。盲解 / 实现产物可与此对照评分。

## ADDED Requirements

### Requirement: REQ-1
级别过滤：严重度序 DEBUG<INFO<WARNING<ERROR；低于配置级别的调用不写 stream，等于或高于则写入。

#### Scenario: REQ-1 验收
- **WHEN** 按 REQ-1 描述触发对应行为
- **THEN** 四个级别的过滤边界正确。

### Requirement: REQ-2
两种格式：text 输出 `LEVEL message` 行；json 输出单行 JSON 对象，恰含 level 与 msg 两键，中文不转义。

#### Scenario: REQ-2 验收
- **WHEN** 按 REQ-2 描述触发对应行为
- **THEN** 两种格式的行结构正确。

### Requirement: REQ-3
缺省与防御：config 缺 level 按 INFO、缺 format 按 text；未知 level 值（构造时）抛 `ValueError("unknown_level:<值>")`。

#### Scenario: REQ-3 验收
- **WHEN** 按 REQ-3 描述触发对应行为
- **THEN** 缺省值生效，非法级别报错。
