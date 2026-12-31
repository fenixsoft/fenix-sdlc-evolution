# 文章标签云渲染 参考规格（金标对照）

> 供金标对照使用：本卡各 REQ 的规范化 SPEC 形态。盲解 / 实现产物可与此对照评分。

## ADDED Requirements

### Requirement: REQ-1
每个有效标签渲染为一个 `<a class="tag">`，文本为标签名且做 HTML 转义（`&`、`<`、`>` 不破坏结构），`data-count` 属性为该标签计数的十进制字符串。

#### Scenario: REQ-1 验收
- **WHEN** 按 REQ-1 描述触发对应行为
- **THEN** 锚点数与有效标签数一致，文本与 data-count 与输入一致，特殊字符被转义。

### Requirement: REQ-2
锚点按计数降序排列；计数相同时按标签名字典序升序。

#### Scenario: REQ-2 验收
- **WHEN** 按 REQ-2 描述触发对应行为
- **THEN** 渲染顺序为计数降序、同计数按名称升序。

### Requirement: REQ-3
tags 为空/None 时返回只含 `class="tag-cloud"` 的空容器；非 dict 元素、缺 tag/count、类型不符的元素一律跳过，不抛异常。

#### Scenario: REQ-3 验收
- **WHEN** 按 REQ-3 描述触发对应行为
- **THEN** 空输入返回空容器；非法元素不出现且不抛异常。
