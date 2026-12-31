# 商品价格表渲染 参考规格（金标对照）

> 供金标对照使用：本卡各 REQ 的规范化 SPEC 形态。盲解 / 实现产物可与此对照评分。

## ADDED Requirements

### Requirement: REQ-1
format_price：1234 → `¥12.34`；CNY/USD/EUR 分别以 `¥`/`$`/`€` 前缀，其余货币以货币代码为前缀（如 `AUD9.90`）；负数以 `-` 开头（负号在符号前）。

#### Scenario: REQ-1 验收
- **WHEN** 按 REQ-1 描述触发对应行为
- **THEN** 各币种/负数格式化结果与规则一致。

### Requirement: REQ-2
render_price_table 返回 `<table class="price-table">`，表头含「商品」「价格」，每行 `<tr data-name="...">`（name 做 HTML 转义）。

#### Scenario: REQ-2 验收
- **WHEN** 按 REQ-2 描述触发对应行为
- **THEN** 表格/表头/行属性齐备，名称转义。

### Requirement: REQ-3
数据行按 cents 降序排列。

#### Scenario: REQ-3 验收
- **WHEN** 按 REQ-3 描述触发对应行为
- **THEN** 行序为价格降序。

### Requirement: REQ-4
条目含 original_cents 时，价格单元格先渲染 `<s>原价格式化</s>` 再渲染现价。

#### Scenario: REQ-4 验收
- **WHEN** 按 REQ-4 描述触发对应行为
- **THEN** 含原价条目先划线价后现价。

### Requirement: REQ-5
表格末尾渲染 `<tr class="total">`：单元格为「合计」与全部有效条目 cents 之和的 CNY 格式化。

#### Scenario: REQ-5 验收
- **WHEN** 按 REQ-5 描述触发对应行为
- **THEN** 合计行恰一个且金额正确。

### Requirement: REQ-6
无有效条目时返回 `<p class="empty">暂无商品</p>`；缺 name 或 cents 非 int 的条目跳过且不抛异常。

#### Scenario: REQ-6 验收
- **WHEN** 按 REQ-6 描述触发对应行为
- **THEN** 空态文案固定；非法条目被跳过。
