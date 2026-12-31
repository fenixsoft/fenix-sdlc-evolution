# 命令处理管道 参考规格（金标对照）

> 供金标对照使用：本卡各 REQ 的规范化 SPEC 形态。盲解 / 实现产物可与此对照评分。

## ADDED Requirements

### Requirement: REQ-1
解析门：非 dict、缺 action 或 payload、action 非 str、payload 非 dict → `error="invalid_command"`，执行器不运行。

#### Scenario: REQ-1 验收
- **WHEN** 按 REQ-1 描述触发对应行为
- **THEN** 四类畸形输入全被解析门拦下。

### Requirement: REQ-2
校验门：validator 返回 False → `error="invalid_payload"`；未注册 action → `error="unknown_action"`（先于校验门）。

#### Scenario: REQ-2 验收
- **WHEN** 按 REQ-2 描述触发对应行为
- **THEN** 两道门的 error 码与触发顺序正确。

### Requirement: REQ-3
执行与上下文：executor 收到 (payload, context)（context 缺省 {}），返回值放 `result`；executor 抛异常 → `error="executor_error"` 不上抛。

#### Scenario: REQ-3 验收
- **WHEN** 按 REQ-3 描述触发对应行为
- **THEN** 上下文注入与异常隔离正确。

### Requirement: REQ-4
审计行：sink 每次调用收到一行 JSON，恰含 `audit_id`（跨调用从 1 递增）、`action`、`ok` 三键；invalid_command 也审计。

#### Scenario: REQ-4 验收
- **WHEN** 按 REQ-4 描述触发对应行为
- **THEN** 审计行结构与 audit_id 递增正确。

### Requirement: REQ-5
脱敏：审计中的 payload 副本内，键名（大小写不敏感）含 password 或 secret 的值替换为 `"***"`；executor 收到的原 payload 不受影响。

#### Scenario: REQ-5 验收
- **WHEN** 按 REQ-5 描述触发对应行为
- **THEN** 脱敏只影响审计副本。

### Requirement: REQ-6
审计带 payload：审计行（脱敏后）包含 `payload` 键；无 sink 时不审计但 run 正常返回。

#### Scenario: REQ-6 验收
- **WHEN** 按 REQ-6 描述触发对应行为
- **THEN** 无 sink 退化安全。
