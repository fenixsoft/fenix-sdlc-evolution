# ADR-019：机器人维护者零核心耦合

date: 2027-01-01
status: accepted

## Context

评测闭环要对 fenix 自进化候选做接受裁决：轮询 pending 条目、读候选草稿、
必要时 POST accept / reject。最直接的做法是在 fenix 侧为评测加字段（如
prediction）、加端点或改 gates，但这会让评测需求渗入产品核心，两个系统
的演进互相锁死；prediction（预测的指标 / 方向 / 幅度 / 期限 / 依据）是
PACE 接受规则的必备证据，fenix 没有也不需要为此提供字段。

## Decision

评测器作为「机器人维护者」对 fenix 的一切驱动只走既有外部 HTTP 接口：
GET /api/evolution/items 与 GET /api/evolution/draft 只读，POST
/api/evolution/accept|reject 是仅有的两个写端点，不为评测新增 fenix
gates / 页面 / 端点 / 字段。prediction 从候选草稿 proposal 的
`## Prediction` 围栏 yaml 解析（零核心约定 H-2），fenix 侧零感知。
fenix「允许框架自改进」开关保持关闭，评测不触碰。对 fenix 的写操作
一律 dry-run 缺省，显式 `--live` 才发 POST。

## Consequences

fenix 核心零改动，耦合面收敛在既有 API 参考文档锁定的契约上（契约测试
对文档字段锁 items 解析与 accept/reject 请求体）。代价：草稿文档格式
（`## Prediction` 围栏、git diff 围栏）成为评测侧的事实契约，格式漂移的
条目静默落到 unpredicted / unmaterialized 而非报错；dry-run 缺省意味着
生产化必须显式 `--live`，漏配时只产出结果卡、不发裁决。
