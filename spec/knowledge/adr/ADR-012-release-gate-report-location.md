# ADR-012：发布门报告落位隔离——reports/gate 不入共享 runs 通道

date: 2026-12-31
status: accepted

## Context

共享 `evaluation/runs/` 被聚合器与作废工具按 `*.json` glob 全量消费；发布门报告是判定产物（pass/fail + reasons 枚举 + 三源计数），口径与之不同，混入共享目录即双口径污染——与 fault gym 运行记录（ADR-006）同源的问题在报告侧再现。同时门报告需要一条免配置的通道让观测面找到最新门批次。

## Decision

- 门报告一律落 `evaluation/reports/gate/<批次>/gate_report.json`，不写共享 `evaluation/runs/`（沿 fault gym 私有目录先例）。
- 报告结构由 `evaluation/reports/release_gate_schema.json` 固定：`schema_version=1.0`、`kind=release_gate`、12 必填键、`additionalProperties=false`、强制携带 MDE（verdict 面 1 格、保持率面 0.204）；修订门输出必须同步改 schema 文件。
- 观测面发现协议：`report_html.py` 以 `<reports 根>/gate/*/gate_report.json` 目录发现 + `generated_at` 排序取最新一份（目录名兜底平局），`--gate-report` 显式覆盖。

## Consequences

- 聚合与作废工具零干扰：门判定与运行记录各守各的口径，跨口径统计须显式双读而不是靠 glob 顺带带入。
- 观测面零配置即可渲染最新门批次，不感知 gate 批次语义。
- 代价：门输出、schema 文件、观测面锚点集（`GATE_ANCHORS`）三处耦合；扩展门字段或输入路的 SPEC 必须三处同步，不可只改其一。