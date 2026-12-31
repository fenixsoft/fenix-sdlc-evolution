# 文档站面包屑导航 参考规格（金标对照）

> 供金标对照使用：本卡各 REQ 的规范化 SPEC 形态。盲解 / 实现产物可与此对照评分。

## ADDED Requirements

### Requirement: REQ-1
按 `/` 分割路径，非末级每段渲染一个链接，href 为从根到该段的累积路径（首链接为 `/` 首页）。

#### Scenario: REQ-1 验收
- **WHEN** 按 REQ-1 描述触发对应行为
- **THEN** 链接 href 序列等于各级累积路径。

### Requirement: REQ-2
最后一级渲染为 `<span class="current">`（非链接），段名与`data-path`（到该级的累积路径）可见。

#### Scenario: REQ-2 验收
- **WHEN** 按 REQ-2 描述触发对应行为
- **THEN** 末级是 class=current 的 span 而非链接。

### Requirement: REQ-3
根路径 `/` 或空串只渲染「首页」current（无链接）；连续斜杠产生的空段忽略；段名与 href 做 HTML 转义。

#### Scenario: REQ-3 验收
- **WHEN** 按 REQ-3 描述触发对应行为
- **THEN** 根路径无链接；空段被忽略；特殊字符被转义。
