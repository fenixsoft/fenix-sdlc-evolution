## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 full；依赖：author-l2-greenfield-requirement-cards。执行时机：立即。

## Goals

- 每卡给出有效性赤字与 CI

## Decisions

- D1 裸 implementer 固定模型与 prompt
- D2 缺 reference_spec 的卡跳过并标 null

## Risks

- 卡不足 10 → 报告标 n 与功效
