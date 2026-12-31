# 报表导出器 v2 迁移 参考规格（金标对照）

> 供金标对照使用：本卡各 REQ 的规范化 SPEC 形态。盲解 / 实现产物可与此对照评分。

## ADDED Requirements

### Requirement: REQ-1
列映射：CSV 首行为 headers_map 的中文表头（按映射序）；每数据行按映射键取值，缺键以空串占位。

#### Scenario: REQ-1 验收
- **WHEN** 按 REQ-1 描述触发对应行为
- **THEN** 表头与行取值/缺键占位正确。

### Requirement: REQ-2
RFC4180 转义：值含逗号/双引号/换行时整格双引号包裹且内部双引号翻倍；干净值不加引号。

#### Scenario: REQ-2 验收
- **WHEN** 按 REQ-2 描述触发对应行为
- **THEN** 三类特殊字符转义正确，干净值无引号。

### Requirement: REQ-3
货币格式化：price_cols 中的列，值为 int（分）→ 输出 `¥x.xx`；非 int 值（含 bool）→ 该单元格输出空串且记入 errors（行号为数据行序号）。

#### Scenario: REQ-3 验收
- **WHEN** 按 REQ-3 描述触发对应行为
- **THEN** 货币格式与非法值处理正确。

### Requirement: REQ-4
汇总行：末行首格为 summary_label，各 price 列输出有效分值合计的货币格式化，其余列输出空串。

#### Scenario: REQ-4 验收
- **WHEN** 按 REQ-4 描述触发对应行为
- **THEN** 汇总行结构与合计正确。

### Requirement: REQ-5
错误收集结构：errors 按扫描顺序累积，row 从 1 起按数据行计（不含表头）。

#### Scenario: REQ-5 验收
- **WHEN** 按 REQ-5 描述触发对应行为
- **THEN** errors 结构与行号口径正确。

### Requirement: REQ-6
空输入：rows 为空时输出仅表头 + 汇总行（合计 ¥0.00），errors 为空。

#### Scenario: REQ-6 验收
- **WHEN** 按 REQ-6 描述触发对应行为
- **THEN** 空输入输出与错误集正确。
