## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 full；依赖：add-metrics-v3-outcome-product-layers,add-eval-observability-report。执行时机：立即。

## Goals

- 抽样按月确定
- 回归清单可追溯

## Decisions

- D1 告警文件落 `evaluation/reports/replay_<YYYY-MM>/alert.json`，由观测面读取
- D2 cron 安装是人工步骤

## Risks

- 患者树时代漂移 → 报告标 era 风险
