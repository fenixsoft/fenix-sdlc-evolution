# ADR-011：金丝雀集形态防火墙——set.json 只存 ID 与哈希，不入任务内容

date: 2026-12-31
status: accepted

## Context

私有金丝雀（L4）的抗过拟合价值依赖「开发过程不可见」：金丝雀集需要入库以支撑发布门与季度轮换的可复现审计，但三源池条目（L1 manifest、L2A 任务包、L2B 卡）都携带任务内容字段——任何一种把内容透传进 set.json，都会让开发者与进化过程直接窥见金丝雀格，尺子失效。

## Decision

- `evaluation/canary/set.json` 入库；成员键收白名单：`id` / `source` / `stratum` / `content_sha256` / `status` / `added_quarter`，外加轮换标记元数据（`released_quarter` / `release_reason`）；白名单之外出现内容字段即防火墙违规。
- `content_sha256` 锚定池条目 / 任务包目录 / 卡目录内容，供漂移检测；池内容本体留在各池 manifest，不进金丝雀面。
- 后续任何 SPEC（观测面、归档、工具扩展）引用金丝雀格只能经 ID 与哈希，不得把任务内容写进 set.json 或其他入库物。

## Consequences

- 金丝雀集可入库审计、可确定性重建（同季度 + 同池快照 sha256），同时零任务内容泄漏进仓库。
- 代价：金丝雀格的运行结果与格本身的关联只能反向经池 manifest 按 ID 解析；池内容漂移可由 `content_sha256` 检出，但对齐处置是人工步骤。