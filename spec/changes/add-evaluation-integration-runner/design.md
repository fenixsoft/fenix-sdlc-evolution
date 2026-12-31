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
- D4 依赖缺席降级：l2_card_exec / tracking / autonomy_level 派生未交付时（依赖 SPEC 尚未完成实现），L2 层与 tracking 写入按 D2 标 layer_error / skipped 不阻断，不自行造桩；autonomy_level 段在 metrics.json 中为 null 占位（与 report_html「接通前显—」一致）；冒烟验收口径 = 已交付依赖链路跑通 + 缺席依赖显式标注

## Risks

- 首次集成暴露各执行器 schema 不一致 → 以 aggregate_metrics 为归一点，记录不一致清单
- 成本失控 → 预算护栏 + dry-run 先行
