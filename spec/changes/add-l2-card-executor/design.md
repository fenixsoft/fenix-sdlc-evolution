## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 full；依赖：author-l2-greenfield-requirement-cards,add-bare-agent-control-arm。执行时机：立即。

## Goals

- 卡 → SPEC → fenix 实现 → 判定全链路一条命令
- fenix 与 bare 两臂记录同 schema，可直接进聚合器

## Decisions

- D1 临时项目在 `evaluation/sandboxes/l2b/<card>/`（gitignored），每格一次性
- D2 SPEC 四件套由卡确定性生成（spec.md 原文入 specs/<cap>/spec.md；tasks 由 REQ 列表生成编号分组），不引入 LLM 起草
- D3 判定只用 l2b_validate 的隐藏 / NFR 测试，不读 fenix 自述

## Risks

- fenix daemon 在空项目上需 verify.yaml → 由执行器按卡 card.yaml 的 kind 生成最小契约
- 卡 tier 高（>8 场景）耗时长 → 首批评测只取 tier ≤4–8
