# 令牌桶限流器 参考规格（金标对照）

> 供金标对照使用：本卡各 REQ 的规范化 SPEC 形态。盲解 / 实现产物可与此对照评分。

## ADDED Requirements

### Requirement: REQ-1
构造时桶为满：连续 try_consume 至多成功 capacity 次（整数容量下），随后返回 False。

#### Scenario: REQ-1 验收
- **WHEN** 按 REQ-1 描述触发对应行为
- **THEN** 满桶初态与容量上限正确。

### Requirement: REQ-2
try_consume(n) 只有当可用 ≥ n 才整笔扣除；不足时返回 False 且可用量不变（不允许部分扣减）。

#### Scenario: REQ-2 验收
- **WHEN** 按 REQ-2 描述触发对应行为
- **THEN** 不足拒扣且状态不变。

### Requirement: REQ-3
时钟推进 dt 秒后回填 refill_per_sec×dt，累计不超过 capacity（虚拟时钟经 clock 注入推进）。

#### Scenario: REQ-3 验收
- **WHEN** 按 REQ-3 描述触发对应行为
- **THEN** 回填量与封顶正确。

### Requirement: REQ-4
wait_consume(n) 在不足时通过注入的 clock.sleep 分批等待，直至足量后完成扣减（FakeClock 下不真睡眠）。

#### Scenario: REQ-4 验收
- **WHEN** 按 REQ-4 描述触发对应行为
- **THEN** 等待扣减经注入 sleep 完成且不真睡眠。

### Requirement: REQ-5
available() 返回当前可用 token 数（浮点），与消费/回填状态一致。

#### Scenario: REQ-5 验收
- **WHEN** 按 REQ-5 描述触发对应行为
- **THEN** available 与内部状态一致。

### Requirement: REQ-6
非整数回填可累积：以 0.5 个/秒速率推进 1 秒两次，第三次 1 个消费应当成功（累计 1.0）。

#### Scenario: REQ-6 验收
- **WHEN** 按 REQ-6 描述触发对应行为
- **THEN** 小数累积口径正确。
