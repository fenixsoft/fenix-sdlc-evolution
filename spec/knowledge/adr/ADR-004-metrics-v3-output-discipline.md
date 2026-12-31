# ADR-004：度量 v3 输出纪律——连续量、null 不伪装、占位段分期接通

date: 2026-12-31
status: accepted

## Context

度量模型从 v2.1 的四个举例维度升级为业界框架三层模型（结果层 / 产品层 / 诊断层 + 护栏），聚合器要在同一 CLI 输出里同时服务旧消费方（v2.1 三段）与新口径。缺口字段如何呈现、产品层与诊断层何时接通，若不统一裁定，各字段会各自为政——有的填 0、有的缺段、有的临时编 verdict，下游报告与 Goodhart 绊线都无法建立在稳定口径上。

## Decision

- 结果层字段一律输出连续量与分布 `{n, median, p90, max}`，二元 verdict 仅保留在 v2.1 字段。
- null 纪律：字段不可得时输出 null（JSON），绝不输出 0；报告渲染为「—」由报告侧（add-eval-observability-report）负责。护栏字段的 0.0 仅限「检查机制在场且确认零事件」；检查机制不在场（运行产物无 `tests.diff` 类 diff、无 L3 扰动窗口）时仍输出 null。
- handoff_overall 取交接四代理的几何平均，任一维为 0 则整体为 0（链式交接短板归零即下游全废）。
- 产品层与诊断层只定义 schema 占位（输出段存在、值恒 null），由后续 SPEC 接通：产品层 ← L2 隐藏测试与静态分析，诊断层 ← add-diagnostics-aggregation。聚合器缺省同时输出 v2.1 + v3 两套（`--schema` 可切换），旧消费方零破坏。

## Consequences

- 后续接通 SPEC 只填值不改结构：产品层 / 诊断层接通时无需再动聚合器输出形态；报告与下游把 null 视为「不可判」而非 0，Goodhart 绊线在检查机制不在场的 run 上保持沉默，直到真实检测源（add-fault-injection-gym）接通。
- 代价：归档回填中早期记录字段不全时大面积 null，需在报告以字段覆盖率表显式标注；事件定义依赖 STATE 字段名，fenix 升级改名会破坏口径，由 fixture 契约测试钉住。
