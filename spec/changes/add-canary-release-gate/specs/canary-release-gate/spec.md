## ADDED Requirements

### Requirement: 轮换
`canary.py rotate` SHALL 保持集合规模与各族比例，轮出者标记 `released`。

#### Scenario: 规模不变
- **WHEN** 对 30 格池 rotate 1/3
- **THEN** 集合规模不变，各族比例 ±1 格

### Requirement: 发布门
`release_gate.py` SHALL 输出 pass/fail 报告，金丝雀回归超阈或池不足即 fail。

#### Scenario: fail-closed
- **WHEN** fixture 金丝雀结果回归 2 格
- **THEN** 报告 `gate: fail` 并列回归格

#### Scenario: 池不足
- **WHEN** 可用金丝雀格数不足集合规模
- **THEN** 报告 `gate: fail`，标注 `insufficient`
