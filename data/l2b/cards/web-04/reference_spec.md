# 评论区嵌套渲染 参考规格（金标对照）

> 供金标对照使用：本卡各 REQ 的规范化 SPEC 形态。盲解 / 实现产物可与此对照评分。

## ADDED Requirements

### Requirement: REQ-1
每条评论渲染 `<div class="comment">`，携带 data-id 与作者 `<b class="author">`、正文 `<p class="text">`（文本转义）。

#### Scenario: REQ-1 验收
- **WHEN** 按 REQ-1 描述触发对应行为
- **THEN** 结构字段齐备、文本转义。

### Requirement: REQ-2
reply_to 指向存在 id 的评论渲染为父节点内部子节点；父不存在或自引用的孤儿按顶层渲染；输入顺序为同层顺序。

#### Scenario: REQ-2 验收
- **WHEN** 按 REQ-2 描述触发对应行为
- **THEN** 回复嵌套在父节点内；孤儿在顶层。

### Requirement: REQ-3
relative_time 分档：差 <60 秒 `刚刚`；<60 分钟 `N 分钟前`；<24 小时 `N 小时前`；<30 天 `N 天前`；更早返回 UTC 日期 `YYYY-MM-DD`。

#### Scenario: REQ-3 验收
- **WHEN** 按 REQ-3 描述触发对应行为
- **THEN** 五档时间文案与规则一致。

### Requirement: REQ-4
hidden 为 True 的评论 data-id 仍在，但正文替换为`<p class="text muted">该评论已隐藏</p>`，原文不出现在渲染结果。

#### Scenario: REQ-4 验收
- **WHEN** 按 REQ-4 描述触发对应行为
- **THEN** 隐藏评论正文不可见且 data-id 保留。

### Requirement: REQ-5
正文中 11 位连续数字按「前 3 位 + **** + 后 4 位」脱敏（如 13812345678 → 138****5678）；非 11 位数字串不动。

#### Scenario: REQ-5 验收
- **WHEN** 按 REQ-5 描述触发对应行为
- **THEN** 11 位号码中间四位被掩码，其他数字串不变。

### Requirement: REQ-6
data-floor 按 DOM 渲染顺序（深度优先、同层按输入序）从 1 起连续递增。

#### Scenario: REQ-6 验收
- **WHEN** 按 REQ-6 描述触发对应行为
- **THEN** data-floor 从 1 连续递增且与渲染顺序一致。
