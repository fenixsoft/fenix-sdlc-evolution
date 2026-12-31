## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 full；依赖：无。执行时机：立即。

## Goals

- 缺口显「—」不显 0
- 零外部依赖、可归档、单文件 < 2MB
- 对 v2.1 与 v3 schema 均可渲染

## Decisions

- D1 纯静态：无 JS 动画，交互只用 `<details>`
- D2 数值 tabular-nums；表格为主视图
- D3 字段容错：缺字段 / null → 「—」；schema 版本从 metrics.json 读取，缺省 v2.1

## Risks

- runs 数量大导致 HTML 过大 → 抽屉 JSON 按 arm 分片，超限时只嵌摘要
