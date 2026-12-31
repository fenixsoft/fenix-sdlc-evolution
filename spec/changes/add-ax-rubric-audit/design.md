## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 full；依赖：add-context-disturbance-layer。执行时机：立即。

## Goals

- rubric 本地化到车道级
- judge 异族、安全门、κ 可算

## Decisions

- D1 人工评分不是任务：脚本对 `human_rated=false` 输出 κ=null 并在报告提示
- D2 评分对象 = 车道会话转录 + 其接收的交接物（SPEC 四件套 / 知识页注入）

## Risks

- judge 漂移 → 季度重校准，κ<0.7 时 rubric 回炉
- 异族模型不可得 → 配置允许降级并标 `judge_same_family: true`
