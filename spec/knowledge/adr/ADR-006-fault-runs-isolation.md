# ADR-006：扰动运行记录隔离落盘——faults/runs 不入共享 runs 目录

date: 2026-12-31
status: accepted

## Context

共享 `evaluation/runs/` 被两个工具按 `*.json` glob 全量加载：`aggregate_metrics.py`（其 `record_defect` 要求记录 `verdict` 必填）与 `invalidate_runs.py`（同一 glob 作废口径）。扰动运行记录的字段口径不同（`fault.triggered`、五类 `judgment` 键、无 `verdict`），混入共享目录会产生持续告警噪声、被误作废，携带同名字段时还有双口径污染风险。

## Decision

- 扰动（fault）类运行记录一律落 `evaluation/faults/runs/`，命名沿用 `<spec>.<fault>.<ts>.json`，不写入共享 `evaluation/runs/`。
- `evaluation/faults/` 包目录与后续扰动类 SPEC（add-context-disturbance-layer 的 `context_defects.py` / `context_batch.py`）共用，模块无交叠，包 `__init__.py` 由 add-fault-injection-gym 提供。
- `evaluation/faults/runs/` 产物不入库（.gitignore 覆盖），入库持久物是 `evaluation/reports/<batch>/` 的批报告与 summary。

## Consequences

- 聚合器与作废工具零干扰：两类 runs 目录各守各的口径，跨目录统计须显式双读而不是靠 glob 顺带带入。
- 代价：后续任何新评测工具落运行记录前必须先声明目录归属——共享目录是「聚合器可消费的标准记录」专席，非标准记录一律另立目录，防止再次混入。
