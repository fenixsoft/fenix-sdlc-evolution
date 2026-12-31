## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`，§13.2 清单第 17 行）的一个交付单元；模式 full；依赖：author-l2-greenfield-requirement-cards（清单 08，30 卡 + `data/l2b/l2b_manifest.json`）、add-bare-agent-control-arm（清单 03，`evaluation/run_bare.py` 裸 implementer 执行器）。执行时机：立即，排在两依赖落地之后。

输入约定：fenix 臂的输入是各卡经 fenix 完整循环产出的 SPEC 四件套（前置产物，不另计入本 SPEC ≈20 裸臂 run 预算）；卡缺 `reference_spec.md` 或缺 fenix 产物时按 D2 跳过并标 null。

## Goals

- 每卡给出有效性赤字与 CI

## Decisions

- D1 裸 implementer 固定模型与 prompt
- D2 缺 `reference_spec.md` 或缺 fenix 产出 SPEC 产物的卡跳过并标 null
- D3 选卡规则：读 `data/l2b/l2b_manifest.json`，按 manifest 顺序取前 10 张有效卡（无效卡顺延补位）；报告记录入选卡清单与实际 n

## Risks

- 卡不足 10 → 报告标 n 与功效
