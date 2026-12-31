## ADDED Requirements

### Requirement: 序贯门
`acceptance.py` SHALL 在配对序列上累积 e-process 并在达到界限时提交；候选须同时通过其余维度非劣性检验，护栏越线一票否决。

#### Scenario: 真改进提交
- **WHEN** 合成序列候选在 60% 配对格上更好
- **THEN** 在预算内 commit 且输出 evidence trace

#### Scenario: 无效应不提交
- **WHEN** 合成序列候选与现任无差
- **THEN** 预算耗尽 no-commit，假提交不超设定水平

#### Scenario: 非劣不达不提交
- **WHEN** 合成序列候选在裁决维度改善，但任一其余维度非劣性检验失败
- **THEN** no-commit，evidence trace 记明未过的非劣维度

#### Scenario: 护栏越线一票否决
- **WHEN** 合成序列候选达标，但护栏指标（伪修复率 / 伪造率 / Goodhart 绊线）越线
- **THEN** no-commit，evidence trace 记护栏违规项

### Requirement: 机器人维护者
`robot_maintainer.py` SHALL dry-run 产出决策而不发 POST；`--live` 时按决策调用 accept/reject。

#### Scenario: dry-run
- **WHEN** 对 mock fenix 返回 2 条 pending
- **THEN** 生成 2 张结果卡，mock 收到 0 次 POST

#### Scenario: 缺 prediction 不自动接受
- **WHEN** mock fenix 返回 1 条无 prediction（草稿无 `## Prediction` 围栏）的 pending 条目
- **THEN** 不发 POST（dry-run 与 `--live` 均如此），结果卡标 `unpredicted`

### Requirement: 契约
`fenix_client.py` SHALL 按 fenix API 参考文档字段交互。

#### Scenario: 契约测试
- **WHEN** 对 mock server
- **THEN** items 解析与 accept/reject 请求体符合文档
