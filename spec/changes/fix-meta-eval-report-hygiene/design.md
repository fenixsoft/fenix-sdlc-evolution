## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 fast-track；依赖：无。执行时机：立即。

## Goals

- 零改动搬运已验证的修复
- 验证门用冻结场景原命令独立复核

## Decisions

- D1 只 cherry-pick，不重写
- D2 tasks.md 的勾选态差异以 master 为准（4.1 已人工补勾）

## Risks

- cherry-pick 冲突 → 以 master 为基线手工合入同义改动并说明
