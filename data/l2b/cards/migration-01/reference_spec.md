# 配置读取器 v2 迁移 参考规格（金标对照）

> 供金标对照使用：本卡各 REQ 的规范化 SPEC 形态。盲解 / 实现产物可与此对照评分。

## ADDED Requirements

### Requirement: REQ-1
解析规则与 v1 一致：`key=value` 行、`#` 注释与空行忽略、键值两侧空白剥除；文件不存在时得到空配置且不抛异常。

#### Scenario: REQ-1 验收
- **WHEN** 按 REQ-1 描述触发对应行为
- **THEN** v1 解析行为逐条保留，缺文件安全。

### Requirement: REQ-2
类型推断：`true/false`（大小写不敏感）→ bool；纯整数（可负号）→ int；其余保留 str。

#### Scenario: REQ-2 验收
- **WHEN** 按 REQ-2 描述触发对应行为
- **THEN** 三种类型推断正确。

### Requirement: REQ-3
环境变量覆盖：键 `APP_<KEY 大写（点→下划线）>` 在注入 env 中存在时覆盖配置值，覆盖值同样经 REQ-2 类型推断；无对应变量时用文件值。

#### Scenario: REQ-3 验收
- **WHEN** 按 REQ-3 描述触发对应行为
- **THEN** 覆盖优先级与覆盖值类型推断正确。
