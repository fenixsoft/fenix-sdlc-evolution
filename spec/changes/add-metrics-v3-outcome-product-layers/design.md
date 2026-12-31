## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 full；依赖：无。执行时机：立即。

## Goals

- 结果层与护栏字段可从既有运行记录 / STATE 快照 / lint 结果机械算出
- 交接质量代理的事件定义与设计稿 §2.6.4 逐条对应
- 回填脚本对任意 fenix-harness 检出可重复运行且只读

## Decisions

- D1 连续量优先：结果层字段一律输出连续量与分布 `{n, median, p90, max}`，二元 verdict 仅保留在 v2.1 字段。
- D2 null 纪律：字段不可得时输出 null（JSON），绝不输出 0；报告渲染为「—」由 SPEC add-eval-observability-report 负责。护栏字段的 0.0 仅限「检查机制在场且确认零事件」：检查机制不在场（真实 run 无 `tests.diff` 类产物、无 L3 扰动窗口）时仍输出 null——伪修复/误修的真实 run 检测源 P1 接通（设计稿 §13.2 #09 add-fault-injection-gym）。
- D3 `handoff_overall` 取四维几何平均，任一维为 0 则整体为 0（链式交接短板归零即下游全废）。
- D4 回填脚本只读外部检出，不写 fenix-harness 任何文件；输出落本仓库 `evaluation/reports/archive_backfill/`。
- D5 产品层与诊断层字段本 SPEC 只定义 schema 与占位（输出段存在、值恒 null），由后续 SPEC 接通：产品层 ← L2 隐藏测试与静态分析（设计稿 §13.2 #07/#08），诊断层 ← add-diagnostics-aggregation（§13.2 #12，可并入本 SPEC 作 v3.1 的候选）。

## Risks

- 归档记录字段不全（早期归档无 tokens / rounds）→ 字段级 null 并在报告标注覆盖率
- 事件定义依赖 STATE 字段名，fenix 升级可能改名 → 用 fixture 契约测试钉住，改名即测试失败
