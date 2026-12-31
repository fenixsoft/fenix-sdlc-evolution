## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 full；依赖：无。执行时机：立即。

## Goals

- 每卡自洽：隐藏测试在参考上全绿、spec 不含实现细节、REQ 全部被至少一条测试覆盖
- 族与档位分布均衡

## Decisions

- D1 参考实现打包为 `reference.tar`（单文件交付物）
- D2 NFR 阈值相对参考实现（如异味密度 ≤ 1.5×）而非绝对值
- D3 盲解验证为可选开关，报告记录每卡是否盲解通过

## Risks

- 30 卡单 SPEC 体量大 → tasks 按族分组，partial 收工可按族续做
- 需求卡出题人偏差 → 需求取材真实风格，族内主题分散
