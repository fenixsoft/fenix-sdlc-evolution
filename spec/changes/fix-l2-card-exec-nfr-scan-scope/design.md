## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 fast-track；依赖：无。执行时机：立即。

## Goals

- fenix 臂 L2 判定不被运行时目录污染

## Decisions

- D1 用环境变量注入排除目录，不改 30 张卡；D2 同时清悬空软链（防御双保险）

## Risks

- 无
