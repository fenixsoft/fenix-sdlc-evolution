# 小型数据同步器 参考规格（金标对照）

> 供金标对照使用：本卡各 REQ 的规范化 SPEC 形态。盲解 / 实现产物可与此对照评分。

## ADDED Requirements

### Requirement: REQ-1
拉取-写入全链：全部有效记录分批经 sink 写出；run 返回的 written 等于 sink 实际收到的记录总数。

#### Scenario: REQ-1 验收
- **WHEN** 按 REQ-1 描述触发对应行为
- **THEN** 全链写出与计数一致。

### Requirement: REQ-2
转换：name 前后空白 trim 后写出；qty 缺失时补 1。

#### Scenario: REQ-2 验收
- **WHEN** 按 REQ-2 描述触发对应行为
- **THEN** trim 与 qty 缺省正确。

### Requirement: REQ-3
校验与死信：无 id、trim 后空 name、qty 非 int（含 bool）的记录进死信不写 sink，dead 计数累加。

#### Scenario: REQ-3 验收
- **WHEN** 按 REQ-3 描述触发对应行为
- **THEN** 三类坏记录进死信且不写出。

### Requirement: REQ-4
幂等去重：id 已在 state.seen_ids（历史）或本 run 已写 → skipped 计数且不重复写；新写记录的 id 落 seen_ids。

#### Scenario: REQ-4 验收
- **WHEN** 按 REQ-4 描述触发对应行为
- **THEN** 历史与本 run 重复都跳过。

### Requirement: REQ-5
死信明细：每条死信以 `{"record": 原记录, "reason": "missing_id"|"missing_name"|"bad_qty"}` 追加到 state.dead_letters。

#### Scenario: REQ-5 验收
- **WHEN** 按 REQ-5 描述触发对应行为
- **THEN** 死信结构三 reason 正确。

### Requirement: REQ-6
指标：sync.records_total 按处理的记录数、written/dead/skipped 按各口径经 registry.incr 累加。

#### Scenario: REQ-6 验收
- **WHEN** 按 REQ-6 描述触发对应行为
- **THEN** 四个指标键累计正确。

### Requirement: REQ-7
审计：每处理完一批向 audit sink 写一行 JSON，恰含 `{"batch": 批号(1起), "written", "dead"}`。

#### Scenario: REQ-7 验收
- **WHEN** 按 REQ-7 描述触发对应行为
- **THEN** 审计行结构正确。

### Requirement: REQ-8
断点续传：state.checkpoint 记录已处理批数；run(max_batches=1) 只处理一批；resume=True 时从 checkpoint 之后继续；全部处理完 checkpoint == 总批数。

#### Scenario: REQ-8 验收
- **WHEN** 按 REQ-8 描述触发对应行为
- **THEN** 断点续传跨调用衔接。

### Requirement: REQ-9
结果口径：written + skipped + dead == 本次处理的记录数；checkpoint 为累计处理批数。

#### Scenario: REQ-9 验收
- **WHEN** 按 REQ-9 描述触发对应行为
- **THEN** 汇总口径自洽。
