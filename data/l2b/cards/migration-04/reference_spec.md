# API 客户端 v2 迁移 参考规格（金标对照）

> 供金标对照使用：本卡各 REQ 的规范化 SPEC 形态。盲解 / 实现产物可与此对照评分。

## ADDED Requirements

### Requirement: REQ-1
成功归一：transport 返回 status<400 时得到 `{"ok": True, "status": .., "body": ..}`，transport 恰被调用 1 次。

#### Scenario: REQ-1 验收
- **WHEN** 按 REQ-1 描述触发对应行为
- **THEN** 归一结构与单次调用正确。

### Requirement: REQ-2
4xx 不重试：transport 恰调用 1 次，返回 `{"ok": False, "status": 4xx, "body": .., "error": "client"}`，不抛异常。

#### Scenario: REQ-2 验收
- **WHEN** 按 REQ-2 描述触发对应行为
- **THEN** 4xx 直返不重试。

### Requirement: REQ-3
5xx 重试：retries=2 时最多尝试 3 次；始终 5xx 则抛 `ClientError("server")`。

#### Scenario: REQ-3 验收
- **WHEN** 按 REQ-3 描述触发对应行为
- **THEN** 5xx 重试次数与终态分类正确。

### Requirement: REQ-4
瞬时故障恢复：先抛 ConnectionError 后成功 → ok=True 且尝试 2 次；始终 ConnectionError → 抛 `ClientError("network")`。

#### Scenario: REQ-4 验收
- **WHEN** 按 REQ-4 描述触发对应行为
- **THEN** 网络瞬时恢复与耗尽分类正确。

### Requirement: REQ-5
TimeoutError 始终抛出 → 重试耗尽后抛 `ClientError("timeout")`。

#### Scenario: REQ-5 验收
- **WHEN** 按 REQ-5 描述触发对应行为
- **THEN** 超时分类正确。

### Requirement: REQ-6
退避钩子：每次重试前调用注入 sleep(尝试序号)（1 起递增）；成功路径与 4xx 不触发 sleep。

#### Scenario: REQ-6 验收
- **WHEN** 按 REQ-6 描述触发对应行为
- **THEN** sleep 序号与触发面正确。
