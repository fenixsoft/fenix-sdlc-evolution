## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 fast-track；依赖：add-metrics-v3-outcome-product-layers。执行时机：立即。

## Goals

- 只读派生、证据可追溯、缺证据显「—」不升级

## Decisions

- D1 触点 = 审批 / 裁决 / 解冻 / 告警处置各计 1
- D2 A3/A4 证据缺失时级别不超 A2 且 evidence 标注缺项
- D3 触点源与 A0–A2 判定表：告警处置 ← `admin_alerts.json` 关联告警（复用 `metrics_v3.load_admin_alerts`）；裁决 ← `arbiter_ledger.jsonl` 按 SPEC 关联条目；审批无独立台账（`.fenix/approve_push_request.json` 为消费即焚文件信号），按「approve_mode=manual 下完成类终态视为 approve 触点 ≥1」推定，`admin_state_history.json` 状态迁移可作佐证；解冻无独立事件台账，以冻结类告警处置与 STATE frozen 存在性代理。判定（完成类终态 = status ∈ done/pushed/merged/archived）：非 approve 触点 ≥3 → A0；非 approve 触点 = 0 且 approve 触点 ≥1 → A1；非 approve 触点 = 0 且零 approve → A2；非 approve 触点 1–2 → A2（例外介入后恢复）；非完成类终态（cancelled/blocked_parked）与非终态不派生（autonomy_level = null，evidence 标 not_completed / not_terminal）。设计稿 §2.4 的 A2 证据门「自主完成率 ≥ 80%」是项目级汇总视角，作用于项目级分布，不进入单 SPEC 判定。
- D4 口径衔接：本指标触点含审批（设计稿 §2.4 计入），既有 `autonomous_completion_rate` 触点不含审批（`_is_autonomous`：error 为空且无关联告警）；两口径并存、A2 的 autonomous_completion 证据沿用 `_is_autonomous`，实现不得静默统一。

## Risks

- STATE 字段改名 → fixture 契约
