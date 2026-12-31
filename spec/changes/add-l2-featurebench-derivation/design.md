## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 full；依赖：无。执行时机：立即。

## Goals

- 任务自洽可判定；描述与实现无关
- 管线对任意带测试仓库可重复

## Decisions

- D1 任务粒度 = 跨 ≥2 commit 的特性，由单测反向切片
- D2 隐藏测试与 P2P 测试均自上游仓库原样抽取落盘不改写，每任务包含 task.md / hidden_tests.py / p2p_tests.py；P2P 取同模块其余测试
- D3 每任务附 `family` 标签（web / api / cli / library / migration / cross-module）

## Risks

- 上游仓库许可证 → 只存测试与描述，不存源码；源码经克隆临时获取
- 任务过易/过难 → validate 报告分布，人工抽检
