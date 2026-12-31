## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 full；依赖：add-eval-observability-report,add-l2-featurebench-derivation,author-l2-greenfield-requirement-cards。执行时机：立即。

## Goals

- 轮换保持规模与分层
- 门 fail-closed

## Decisions

- D1 set.json 入库但只含 ID/哈希，不含任务内容
- D2 回归阈值与噪声带来自协议 §6.4

## Risks

- 池不足 → 报告标 insufficient 并 fail-closed
