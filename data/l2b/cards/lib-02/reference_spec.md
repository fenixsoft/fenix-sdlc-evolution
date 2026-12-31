# 语义版本号解析比较 参考规格（金标对照）

> 供金标对照使用：本卡各 REQ 的规范化 SPEC 形态。盲解 / 实现产物可与此对照评分。

## ADDED Requirements

### Requirement: REQ-1
parse_version：`"1.2.3"` → `(1, 2, 3)`；允许可选 `v`/`V` 前缀；两位版本（`"1.2"`）补零为 `(1, 2, 0)`。

#### Scenario: REQ-1 验收
- **WHEN** 按 REQ-1 描述触发对应行为
- **THEN** 前缀剥离与补零口径正确。

### Requirement: REQ-2
非法输入（缺段如 `"1"`、非数字段、负数段、前后含空白以外的杂质）抛 `ValueError`，消息含原始输入。

#### Scenario: REQ-2 验收
- **WHEN** 按 REQ-2 描述触发对应行为
- **THEN** 各类非法输入抛 ValueError 且消息含原文。

### Requirement: REQ-3
compare_versions 逐段比较返回 -1/0/1：`1.2.3 < 1.10.0`（数值比较而非字典序），相等返回 0。

#### Scenario: REQ-3 验收
- **WHEN** 按 REQ-3 描述触发对应行为
- **THEN** 数值化逐段比较结果正确。
