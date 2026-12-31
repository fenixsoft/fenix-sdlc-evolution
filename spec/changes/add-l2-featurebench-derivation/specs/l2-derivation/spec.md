## ADDED Requirements

### Requirement: 任务派生
`l2_derive.py` SHALL 从仓库产出任务包，每包含 task.md / hidden tests / p2p tests / base_commit / reference_commit。

#### Scenario: fixture 派生
- **WHEN** 对 `tests/fixtures/l2_mini_repo/` 运行
- **THEN** 产出 1 个任务包且 manifest 记录 family

### Requirement: 自洽验证
`l2_validate.py` SHALL 在 reference 提交上验证隐藏测试全过、base 提交上至少一个失败、P2P 两端全过。

#### Scenario: 验证通过
- **WHEN** 对派生的 fixture 任务运行 validate
- **THEN** 三项均 true；任一 false 则任务标 invalid 不入 manifest

### Requirement: 规模
`data/l2a/l2a_manifest.json` SHALL 含 20 个有效任务。

#### Scenario: 计数
- **WHEN** 读取 manifest
- **THEN** `valid_count = 20` 且每任务有 family
