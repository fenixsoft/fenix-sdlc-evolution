## ADDED Requirements

### Requirement: 两臂对照
脚本 SHALL 对每卡跑两臂并输出差值。

#### Scenario: 差值表
- **WHEN** fixture 2 卡运行
- **THEN** 每卡 pass 差与 tokens 差，CI 字段存在

### Requirement: 缺参考处理
缺 `reference_spec.md` 或缺 fenix 产出 SPEC 产物的卡 SHALL 跳过并标 null。

#### Scenario: null 口径
- **WHEN** fixture 1 卡缺参考（`reference_spec.md` 或 fenix 产物）
- **THEN** 该卡 `gap: null` 且 `skipped: true`
