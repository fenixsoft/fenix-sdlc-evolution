## ADDED Requirements

### Requirement: 级别派生
`autonomy_level.py` SHALL 按触点数与证据输出 A0–A4 与证据清单。

#### Scenario: A1 判定
- **WHEN** fixture SPEC 仅 1 次 approve 触点
- **THEN** 级别 A1

#### Scenario: A2 判定
- **WHEN** fixture SPEC 零触点且 done
- **THEN** 级别 A2，evidence 含 autonomous_completion

### Requirement: 证据缺口
A3/A4 证据缺失 SHALL 不升级并标注。

#### Scenario: 不越级
- **WHEN** 零触点但无 L3 报告
- **THEN** 级别 A2，evidence 标 `A3: —`
