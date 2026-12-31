## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 full；依赖：add-l2-featurebench-derivation,author-l2-greenfield-requirement-cards。执行时机：立即。

## Goals

- 每季度一条命令出健康报告

## Decisions

- D1 可解性抽样比例可配（缺省 10%）
- D2 退役/修复比例 > 10% 触发 `needs_attention`

## Risks

- 可解性复验成本 → 抽样
