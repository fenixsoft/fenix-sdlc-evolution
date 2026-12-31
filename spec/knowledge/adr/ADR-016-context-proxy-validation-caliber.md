# ADR-016：上下文扰动层代理验证口径（B+token 预注册，AX 回填前降标注）

date: 2026-12-31
status: accepted

## Context

上下文扰动层是评测集程序中唯一能回答「AX 量表与 handoff 代理到底测没测到
东西」的组件，需要一份先于运行冻结的通过标准。其中「A 对应维下降 ≥1 分」
这一连词依赖 AX 量表审计（`add-ax-rubric-audit`）落地回填 AX 列，而上下文
扰动层必须先行交付——若等 AX 列齐再跑，整层验证被一个未排期依赖阻塞。

## Decision

上下文扰动层的通过标准 = B 代理在预测方向显著移动（同格两臂配对
bootstrap 95% CI 不跨零且方向与预注册一致）且 token 变化方向为正（AX
论文方向）。「A 对应维下降 ≥1 分」连词待 `add-ax-rubric-audit` 落地回填
AX 列后补判；回填前 `proxy_validated` 结论一律标注「仅 B+token 口径」。
10 格清单与选取规则先于运行固定写入 prereg.yaml，与每类预期方向同批冻结，
运行记录携带其 sha256，重跑无须重新冻结。

## Consequences

报告消费方（观测面、报告索引、后续金丝雀 / 发布门）在回填前读到的
`proxy_validated` 只有 B+token 语义，不得当作全口径代理有效性结论；误读
会高估代理有效性。`add-ax-rubric-audit` 落地后负有回填补判义务，且因
预期方向已冻结，补判只补 AX 列、无须重跑扰动矩阵。token 口径受 subject
能力约束：无真实 usage 流时记 null 禁 0 伪装，冒烟批的 token 结论不可
外推为真实结论。
