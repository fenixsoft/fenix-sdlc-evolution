# 单位换算命令行 参考规格（金标对照）

> 供金标对照使用：本卡各 REQ 的规范化 SPEC 形态。盲解 / 实现产物可与此对照评分。

## ADDED Requirements

### Requirement: REQ-1
长度换算正确：`len 2 km m` 输出 `2000`，`len 1.5 m cm` 输出 `150`；重量换算正确：`weight 500 g kg` 输出 `0.5`（同一套 4 位小数去尾零口径）。

#### Scenario: REQ-1 验收
- **WHEN** 按 REQ-1 描述触发对应行为
- **THEN** 三组换算输出与口径一致。

### Requirement: REQ-2
未知单位（如 `len 1 m ly`）或非法数值（如 `len abc m km`）：退出码 2，stderr 非空且 stdout 无结果数字。

#### Scenario: REQ-2 验收
- **WHEN** 按 REQ-2 描述触发对应行为
- **THEN** 两类错误输入都以 rc=2 + stderr 报告。

### Requirement: REQ-3
无参数或未知子命令：退出码 2，stderr 含 usage 说明并提及 len 与 weight 两个子命令（大小写不敏感）。

#### Scenario: REQ-3 验收
- **WHEN** 按 REQ-3 描述触发对应行为
- **THEN** usage 文案包含两个子命令名。
