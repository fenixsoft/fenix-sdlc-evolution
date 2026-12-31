## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 full；依赖：add-metrics-v3-outcome-product-layers,run-meta-eval-sensitivity-batch,author-l2-greenfield-requirement-cards,add-fault-injection-gym。执行时机：立即。

## Goals

- 假提交概率可控、决策可审计、与 fenix 零核心耦合

## Decisions

- D1 缺 prediction 的条目 → 不自动接受，结果卡标 `unpredicted`
- D2 dry-run 缺省开，生产化需显式 `--live`
- D3 结果卡 JSON 落 `evaluation/results/<item_id>.json`

## Risks

- fenix API 字段变化 → 契约测试对 API 参考文档
- 评测子集运行成本 → 每条目限 dev 子集 10 格
