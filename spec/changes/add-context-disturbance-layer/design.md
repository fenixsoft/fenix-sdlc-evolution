## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 full；依赖：add-fault-injection-gym,add-metrics-v3-outcome-product-layers。执行时机：两依赖实现落地后立即。

## Goals

- 预注册方向先于运行
- 每类缺陷有机械检出（注入确实改变了目标文件）

## Decisions

- D1 缺陷作用于患者沙箱的四件套 / 知识快照 / verify.yaml，不触碰外科医生
- D2 通过标准 = B 代理在预测方向显著移动 且 token 变化方向为正（AX 论文方向）；「A 对应维下降 ≥1 分」连词（§2.6.5 全标准）待 `add-ax-rubric-audit` 落地回填 AX 列后补判，回填前 `proxy_validated` 结论须标注「仅 B+token 口径」
- D3 10 格清单与选取规则先于运行固定写入 prereg.yaml，与每类预期方向同批冻结

## Risks

- 注入未被车道消费（如 implementer 未读该知识页）→ 记录 `defect_consumed` 并在报告分层
