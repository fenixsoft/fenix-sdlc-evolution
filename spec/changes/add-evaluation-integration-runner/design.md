## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 full；依赖：add-metrics-v3-outcome-product-layers,add-eval-observability-report,add-eval-tracking-store,add-bare-agent-control-arm,add-fault-injection-gym,add-diagnostics-aggregation,derive-autonomy-level-metric,add-l2-card-executor。执行时机：立即。

## Goals

- 一条命令完成一次评估并产出可观测报告
- 预算硬护栏
- 各层执行器零改动复用

## Decisions

- D1 配置为唯一事实源（层 / 格清单 / 臂 / 预算 / 超时），解析结果落 `reports/<eval_name>/eval_config_resolved.json`
- D2 任何一层失败不阻断其他层，报告标注 layer_error
- D3 报告区块依设计稿 §12.3；缺口显「—」

## Risks

- 首次集成暴露各执行器 schema 不一致 → 以 aggregate_metrics 为归一点，记录不一致清单
- 成本失控 → 预算护栏 + dry-run 先行
