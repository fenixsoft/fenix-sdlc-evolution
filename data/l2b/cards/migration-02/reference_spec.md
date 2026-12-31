# 日期解析统一迁移 参考规格（金标对照）

> 供金标对照使用：本卡各 REQ 的规范化 SPEC 形态。盲解 / 实现产物可与此对照评分。

## ADDED Requirements

### Requirement: REQ-1
分隔符路由：含 `-` 按 ISO `YYYY-MM-DD`；含 `/` 按美式 `M/D/YYYY`；含 `.` 按欧式 `D.M.YYYY`。各自正确解析为 date 对象。

#### Scenario: REQ-1 验收
- **WHEN** 按 REQ-1 描述触发对应行为
- **THEN** 三种分隔符路由解析正确。

### Requirement: REQ-2
越界与格式非法（13 月、2 月 30 日、段数不对、空串）一律抛 `ValueError` 且消息以 `unparseable:` 开头并含原文。

#### Scenario: REQ-2 验收
- **WHEN** 按 REQ-2 描述触发对应行为
- **THEN** 越界与畸形输入统一 unparseable 报错。

### Requirement: REQ-3
format_iso 输出补零 `YYYY-MM-DD`；对任意合法 date，`parse_any(format_iso(d)) == d` 往返一致。

#### Scenario: REQ-3 验收
- **WHEN** 按 REQ-3 描述触发对应行为
- **THEN** 补零与往返一致。
