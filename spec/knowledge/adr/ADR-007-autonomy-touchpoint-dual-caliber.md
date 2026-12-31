# ADR-007：自主触点双口径并存——autonomy_level 含审批、autonomous_completion_rate 不含

date: 2026-12-31
status: accepted

## Context

v3 结果层有两个度量「自主」的指标：`autonomous_completion_rate`（add-metrics-v3-outcome-product-layers，口径为 `_is_autonomous`：error 为空且无关联告警，触点不含审批）与 `autonomy_level`（derive-autonomy-level-metric，按设计稿 §2.4 触点四类含审批）。两个指标同名「触点」语义不同，后续实现极易顺手统一口径，静默改变任一指标的历史可比性。

## Decision

- 两口径并存是有意裁定，实现不得静默统一：`autonomy_level` 触点含审批（approve_mode=manual 下完成类终态推定 ≥1）；`autonomous_completion_rate` 维持 `_is_autonomous` 口径（不含审批）。
- 交叉点约束：`autonomy_level` 的 A2 证据 autonomous_completion 沿用 `_is_autonomous` 判定（autonomy_level 模块内联同口径实现，避免对 metrics_v3 的反向依赖）。

## Consequences

- 同名「触点」在两指标下语义不同，度量字典须分别注明口径；评测报告交叉引用两指标时须防误读。
- 后续 SPEC 若要统一口径，必须显式提案推翻本裁定并重建两指标的历史口径说明，不得在实现层顺手合并。
