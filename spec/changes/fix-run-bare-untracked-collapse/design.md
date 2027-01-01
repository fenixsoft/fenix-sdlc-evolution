## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 fast-track；依赖：无。执行时机：立即。

## Goals

- R 组患者 bare 臂可运行
- 白名单外残留仍被拦截

## Decisions

- D1 用 `-uall` 单源解决折叠；D2 不放宽白名单

## Risks

- 无（只改盘点命令）
