# 附件上传元数据接口 参考规格（金标对照）

> 供金标对照使用：本卡各 REQ 的规范化 SPEC 形态。盲解 / 实现产物可与此对照评分。

## ADDED Requirements

### Requirement: REQ-1
元数据必填：owner / filename / content_type / size_bytes 缺失或空抛 `missing_field:<键名>`。

#### Scenario: REQ-1 验收
- **WHEN** 按 REQ-1 描述触发对应行为
- **THEN** 四个必填键逐一报出 missing_field:<键名>。

### Requirement: REQ-2
类型白名单 `{image/png, image/jpeg, application/pdf, text/plain}`，其余抛 `unsupported_type`。

#### Scenario: REQ-2 验收
- **WHEN** 按 REQ-2 描述触发对应行为
- **THEN** 白名单外类型被拒。

### Requirement: REQ-3
大小预算：size_bytes 非 int 或 ≤0 抛 `invalid_size`；> 10MB 抛 `too_large`。

#### Scenario: REQ-3 验收
- **WHEN** 按 REQ-3 描述触发对应行为
- **THEN** 非法与超限尺寸被拒。

### Requirement: REQ-4
去重：sha256（缺省对 content 计算）已在 state.by_sha 时返回既有记录，`duplicate: True`，不新增记录。

#### Scenario: REQ-4 验收
- **WHEN** 按 REQ-4 描述触发对应行为
- **THEN** 同 sha 二次登记返回 duplicate=True 且记录数不增。

### Requirement: REQ-5
配额：同一 owner 已占用 + 本次 > quota_bytes（payload 或 state 提供）抛 `quota_exceeded`；未提供配额则不限。

#### Scenario: REQ-5 验收
- **WHEN** 按 REQ-5 描述触发对应行为
- **THEN** 超配额被拒；无配额不限。

### Requirement: REQ-6
存储路径 `path = {owner}/{sha 前 2 位}/{sha}`；filename 中的路径分隔符与白名单外字符归一为 `_`（防路径穿越）。

#### Scenario: REQ-6 验收
- **WHEN** 按 REQ-6 描述触发对应行为
- **THEN** 路径结构正确且穿越字符被归一。

### Requirement: REQ-7
生命周期：记录含 created_at 与 purge_after = created_at + retention_days×86400（retention_days 缺省 30）。

#### Scenario: REQ-7 验收
- **WHEN** 按 REQ-7 描述触发对应行为
- **THEN** purge_after 按 retention 口径计算。

### Requirement: REQ-8
批量：register_batch 单批 >50 抛 `batch_too_large` 且 state 完全不变（原子性）；≤50 全部落盘。

#### Scenario: REQ-8 验收
- **WHEN** 按 REQ-8 描述触发对应行为
- **THEN** 超限批次整体拒绝，state 零变化。

### Requirement: REQ-9
成功返回 `{"ok": True, "duplicate": False, "attachment": {..}}`；attachment 含 id（`att-` + 5 位递增序号）、path、sha256、owner、size_bytes。

#### Scenario: REQ-9 验收
- **WHEN** 按 REQ-9 描述触发对应行为
- **THEN** 成功结构与 id 递增序号正确。
