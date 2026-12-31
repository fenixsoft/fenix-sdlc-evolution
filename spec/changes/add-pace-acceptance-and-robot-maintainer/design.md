## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 full；依赖：add-metrics-v3-outcome-product-layers,run-meta-eval-sensitivity-batch,author-l2-greenfield-requirement-cards,add-fault-injection-gym。执行时机：立即。

## Goals

- 假提交概率可控、决策可审计、与 fenix 零核心耦合

## Decisions

- D1 缺 prediction 的条目 → 不自动接受，结果卡标 `unpredicted`。prediction 无 fenix 字段（H-2 走零核心，设计稿 §13.6）：从草稿 proposal 的 `## Prediction` 围栏 yaml 解析，经 `GET /api/evolution/draft?item_id=&doc=proposal` 取文
- D2 dry-run 缺省开，生产化需显式 `--live`
- D3 结果卡 JSON 落 `evaluation/results/<item_id>.json`
- D4 dev 子集评测走既有批次机制，不为机器人维护者新建运行器：候选草稿物化为补丁臂（`arms/` 既有臂机制），与现任 baseline 在同一 plan 上配对运行（`run_batch.py --plan`，plan 固定 dev 子集 10 格，自 `data/path1|path2` 选格）；草稿无法物化为补丁的条目跳过、结果卡标 `unmaterialized`，不自动接受

## Risks

- fenix API 字段变化 → 契约测试对 API 参考文档
- 评测子集运行成本 → 每条目限 dev 子集 10 格
