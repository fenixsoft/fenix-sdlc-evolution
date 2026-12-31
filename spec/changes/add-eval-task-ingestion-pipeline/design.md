## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 full；依赖：add-l2-featurebench-derivation。执行时机：立即。

## Goals

- 幂等、可配置、带时代风险标记

## Decisions

- D1 只产候选清单，入集仍走人工审阅（人工步骤）
- D2 退役依据 = benchmark_audit 结果

## Risks

- 归档格式漂移 → 容错解析 + 跳过计数
