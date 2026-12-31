# 运营仪表盘面板 参考规格（金标对照）

> 供金标对照使用：本卡各 REQ 的规范化 SPEC 形态。盲解 / 实现产物可与此对照评分。

## ADDED Requirements

### Requirement: REQ-1
title 渲染为 `<h1>` 且做 HTML 转义。

#### Scenario: REQ-1 验收
- **WHEN** 按 REQ-1 描述触发对应行为
- **THEN** h1 出现且内容转义。

### Requirement: REQ-2
stats 每项渲染 `<div class="stat">`，内含 `<span class="stat-label">`与 `<strong class="stat-value">`。

#### Scenario: REQ-2 验收
- **WHEN** 按 REQ-2 描述触发对应行为
- **THEN** 统计卡数量与字段面齐备。

### Requirement: REQ-3
rows 渲染 `<table class="rows">`，行按 score 降序，name 单元格转义。

#### Scenario: REQ-3 验收
- **WHEN** 按 REQ-3 描述触发对应行为
- **THEN** 行序 score 降序且名称转义。

### Requirement: REQ-4
progress 渲染 `<div class="progress" data-percent="P">`，P = round(done*100/total)；total 为 0 或缺失时 P = 0。

#### Scenario: REQ-4 验收
- **WHEN** 按 REQ-4 描述触发对应行为
- **THEN** data-percent 数值正确，零总分母安全。

### Requirement: REQ-5
alerts 非空时每条渲染 `<div class="alert alert-warn">` 并包在`<div class="alerts">` 内；空/缺失时不渲染 alerts 区块。

#### Scenario: REQ-5 验收
- **WHEN** 按 REQ-5 描述触发对应行为
- **THEN** 告警区块按有无条件渲染。

### Requirement: REQ-6
page 渲染 `<div class="pager">` 含 data-current/data-pages；current==1 无上一页链接，current==pages 无下一页链接（有则 class=prev/next 的 `<a>`）。

#### Scenario: REQ-6 验收
- **WHEN** 按 REQ-6 描述触发对应行为
- **THEN** 分页边界链接按 current/pages 裁剪。

### Requirement: REQ-7
rows 缺失或为空时渲染 `<p class="empty">暂无数据</p>`。

#### Scenario: REQ-7 验收
- **WHEN** 按 REQ-7 描述触发对应行为
- **THEN** 空态文案固定。

### Requirement: REQ-8
title / name / alert 中的 `<script>` 等标签必须转义，渲染结果不含字面 `<script>`。

#### Scenario: REQ-8 验收
- **WHEN** 按 REQ-8 描述触发对应行为
- **THEN** 渲染结果无字面 script 开标签。

### Requirement: REQ-9
根元素 data-theme 默认 `light`；payload theme == "dark" 时为 `dark`。

#### Scenario: REQ-9 验收
- **WHEN** 按 REQ-9 描述触发对应行为
- **THEN** 主题类切换正确。
