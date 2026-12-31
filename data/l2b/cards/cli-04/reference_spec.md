# 目录清单命令行 参考规格（金标对照）

> 供金标对照使用：本卡各 REQ 的规范化 SPEC 形态。盲解 / 实现产物可与此对照评分。

## ADDED Requirements

### Requirement: REQ-1
默认树形列出 DIR 的直接子项（不含量点开头的隐藏项），子目录内容跟在其父行之后且按层缩进（每层两个空格）。

#### Scenario: REQ-1 验收
- **WHEN** 按 REQ-1 描述触发对应行为
- **THEN** 树形结构与缩进层级正确。

### Requirement: REQ-2
`--all` 把点开头的隐藏项一并列出。

#### Scenario: REQ-2 验收
- **WHEN** 按 REQ-2 描述触发对应行为
- **THEN** --all 时隐藏项出现。

### Requirement: REQ-3
`--flat` 平铺输出（任何行不以空格开头）。

#### Scenario: REQ-3 验收
- **WHEN** 按 REQ-3 描述触发对应行为
- **THEN** --flat 无缩进。

### Requirement: REQ-4
大小：文件为字节数；目录为递归字节数和；`--human` 时 1024 进位（`<1024` 显 `NB`，其余 `N.NKB/MB`）。

#### Scenario: REQ-4 验收
- **WHEN** 按 REQ-4 描述触发对应行为
- **THEN** 文件/目录/人类可读三种大小口径正确。

### Requirement: REQ-5
`--sort name` 按名字典序升序、`--sort -name` 降序、`--sort size` 按条目大小降序；同层级内部有序。

#### Scenario: REQ-5 验收
- **WHEN** 按 REQ-5 描述触发对应行为
- **THEN** 三种排序生效。

### Requirement: REQ-6
`--depth 1` 只渲染直接子项（不递归子目录内容）；末行 `TOTAL <字节数>` 恒在（TOTAL 为顶层条目递归大小之和，隐藏项未列出则不计入）。

#### Scenario: REQ-6 验收
- **WHEN** 按 REQ-6 描述触发对应行为
- **THEN** 深度限制与 TOTAL 恒在且口径正确。
