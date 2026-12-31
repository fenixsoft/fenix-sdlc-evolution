# 注册接口参数校验 参考规格（金标对照）

> 供金标对照使用：本卡各 REQ 的规范化 SPEC 形态。盲解 / 实现产物可与此对照评分。

## ADDED Requirements

### Requirement: REQ-1
用户名规则：3–20 个字符且仅限字母/数字/下划线（ASCII），违例抛 `ValidationError("invalid_username")`。

#### Scenario: REQ-1 验收
- **WHEN** 按 REQ-1 描述触发对应行为
- **THEN** 合法用户名放行；过短/超长/非法字符抛 invalid_username。

### Requirement: REQ-2
邮箱须含 `@` 与 `.` 且无空白字符，违例抛 `invalid_email`；密码 ≥8 位且同时含字母与数字，违例抛 `invalid_password`。

#### Scenario: REQ-2 验收
- **WHEN** 按 REQ-2 描述触发对应行为
- **THEN** 邮箱与密码规则分别以 invalid_email / invalid_password 报出。

### Requirement: REQ-3
校验全部通过返回 `{"ok": True, "username": .., "email": ..}`，其中 email 统一小写；payload 非 dict 抛 `invalid_payload`。

#### Scenario: REQ-3 验收
- **WHEN** 按 REQ-3 描述触发对应行为
- **THEN** 成功返回结构齐备且 email 小写；非 dict 入参报 invalid_payload。
