# CSV 摘要命令行 参考规格（金标对照）

> 供金标对照使用：本卡各 REQ 的规范化 SPEC 形态。盲解 / 实现产物可与此对照评分。

## ADDED Requirements

### Requirement: REQ-1
`-c name,age` 只输出指定列（表头与数据同步裁剪，顺序按给定列序）。

#### Scenario: REQ-1 验收
- **WHEN** 按 REQ-1 描述触发对应行为
- **THEN** 列裁剪与列序正确。

### Requirement: REQ-2
`--where "age>=30"` 按数值比较过滤行；无匹配行时输出表头（csv）或 []（json）。

#### Scenario: REQ-2 验收
- **WHEN** 按 REQ-2 描述触发对应行为
- **THEN** 数值过滤与空匹配语义正确。

### Requirement: REQ-3
`--sort age` 按该列升序、`--sort -age` 降序；数值列按数值排序（10 应排在 9 之后），非数值列按字典序。

#### Scenario: REQ-3 验收
- **WHEN** 按 REQ-3 描述触发对应行为
- **THEN** 数值列/字符串列排序口径正确。

### Requirement: REQ-4
`--unique` 按整行去重，保留首次出现顺序。

#### Scenario: REQ-4 验收
- **WHEN** 按 REQ-4 描述触发对应行为
- **THEN** 重复行只保留首个。

### Requirement: REQ-5
`--format json` 输出 JSON 数组，元素为 `{表头: 值}` 对象；缺省 CSV 输出。

#### Scenario: REQ-5 验收
- **WHEN** 按 REQ-5 描述触发对应行为
- **THEN** json 结构与 csv 默认输出正确。

### Requirement: REQ-6
只有表头无数据行：csv 输出恰一行表头、json 输出 `[]`，退出码 0。

#### Scenario: REQ-6 验收
- **WHEN** 按 REQ-6 描述触发对应行为
- **THEN** 空数据两格式与退出码正确。
