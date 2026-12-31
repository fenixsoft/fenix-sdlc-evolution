## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 fast-track；依赖：add-metrics-v3-outcome-product-layers。执行时机：立即。

## Goals

- 只读派生、证据可追溯、缺证据显「—」不升级

## Decisions

- D1 触点 = 审批 / 裁决 / 解冻 / 告警处置各计 1
- D2 A3/A4 证据缺失时级别不超 A2 且 evidence 标注缺项

## Risks

- STATE 字段改名 → fixture 契约
