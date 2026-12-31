# ADR-009：月度回放告警契约与批次收录通道

date: 2026-12-31
status: accepted

## Context

月度回放作业（add-monthly-replay-job）需要把回归结果送达消费方并进入「被看见」通道。告警的专门消费方是观测面 v2 发布门面板（设计稿 §12.4），当时尚未立项；已存在的收录通道是观测面 v1 的静态报告链（report_index.py 跨批索引）。若月度作业自定义告警格式、或要求报告链感知 replay 批次语义，v1 与未来 v2 都会被耦合进本作业的产物形态。

## Decision

- 告警契约：`evaluation/reports/replay_<YYYY-MM>/alert.json` 固定最小 schema 恰六键 `month` / `era` / `sampled` / `regressed` / `regressed_n` / `generated_at`，作为观测面与告警消费方的稳定契约；文件无条件落盘，未触发告警由 `regressed_n=0` 表达。
- 收录通道：批次目录同时落 `report.html` 与 `metrics.json`，复用 `report_index.py` 既有目录发现判据（子目录含 metrics.json 或 report.html）自动进跨批索引，观测面 v1 不感知 replay 批次语义；alert.json 的专门告警消费属观测面 v2 发布门面板，不在月度作业范围。

## Consequences

- 观测面 v2 发布门面板立项时以 alert.json 六键为消费起点，月度作业产物形态不变；v1 报告链零改动即可收录月度批次。
- 代价：alert.json 的键成为对外契约——新增键兼容、删改键破坏契约，变更需同步消费方；跨批索引不区分 replay 批次与实验批次语义，只能按目录名 `replay_<YYYY-MM>` 识别；索引页本身不告警，回归的主动呈现依赖 alert 文件或未来面板。
