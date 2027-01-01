## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 fast-track；依赖：无。执行时机：立即。

## Goals

- 评测器从任意 shell 启动裸臂均可运行

## Decisions

- D1 显式设置而非依赖继承；D2 不改其他 env 透传

## Risks

- 无
