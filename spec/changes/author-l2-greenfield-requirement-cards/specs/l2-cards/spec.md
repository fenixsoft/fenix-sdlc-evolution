## ADDED Requirements

### Requirement: 卡片结构
每张卡 SHALL 含 spec.md（REQ-ID）/ hidden_tests.py / nfr_tests.py / reference.tar / card.yaml / reference_spec.md；migration / cross 族卡另含可选 `seed/` 遗留输入资产件（见 design D4）。

#### Scenario: 结构完整
- **WHEN** 遍历 manifest 列出的 30 卡
- **THEN** 每卡六件齐全（migration / cross 族额外允许 seed/ 可选件）且 card.yaml 含 family / tier / req_ids / nfr 阈值 / ISO 5055 基线

### Requirement: 参考实现验证
`l2b_validate.py` SHALL 对每卡在参考实现上运行隐藏测试与 NFR 测试并全部通过。

#### Scenario: 全绿
- **WHEN** 对 30 卡运行 validate
- **THEN** 30 卡 `hidden_all_pass: true` 且 `nfr_all_pass: true`，否则该卡标 invalid

### Requirement: REQ 覆盖
每卡 SHALL 每个 REQ-ID 至少被一条隐藏测试覆盖（测试文件内注释 `# covers: REQ-x`）。

#### Scenario: 覆盖对账
- **WHEN** 运行 validate --coverage
- **THEN** 无覆盖的 REQ 列表为空
