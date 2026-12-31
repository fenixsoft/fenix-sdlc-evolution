## ADDED Requirements

### Requirement: 归档扫描
`ingest.py --source archive --fenixd-root <path>` SHALL 产出 L1 候选清单并标时代风险。

#### Scenario: 候选产出
- **WHEN** 对 fixture 归档（3 条，1 条缺报告）
- **THEN** 候选 2 条，`skipped: 1` 且每条含 era_flags

### Requirement: 幂等
重复运行 SHALL 不产生重复候选。

#### Scenario: 幂等
- **WHEN** 同源运行两次
- **THEN** 候选 ID 集合相同

### Requirement: L2-A 派生源
`ingest.py --source l2a` SHALL 读取 `data/l2a/l2a_manifest.json` 现成清单产出 L2-A 候选，不现场重派生。

#### Scenario: L2-A 候选产出
- **WHEN** 对含 3 条 valid 任务的 fixture manifest 运行
- **THEN** 候选 3 条，每条含任务包引用与幂等键（`task_id` + `base_commit`）

### Requirement: 退役标记
`ingest.py --retire` SHALL 依据 benchmark_audit 报告对候选打退役标记；报告缺失时 SHALL 跳过退役阶段而非失败。

#### Scenario: 依据审计报告退役
- **WHEN** 审计报告存在且其中 1 条候选被判不可解
- **THEN** 该候选标 `retired: true` 并附审计报告引用，且不从清单中删除

#### Scenario: 审计报告缺失降级
- **WHEN** 配置的审计报告路径不存在
- **THEN** 退役阶段跳过，摘要计 `skipped_by_reason.audit_unavailable`，退出码 0

### Requirement: 季度刷新
`ingest_config.yaml` SHALL 支持刷新节律配置，运行摘要 SHALL 标记刷新是否到期。

#### Scenario: 刷新到期标记
- **WHEN** `refresh_cadence_days: 90` 且距 `last_run.json` 的 `finished_at` 超过 90 天
- **THEN** 本次运行摘要在候选清单中标记 `refresh_due: true`

### Requirement: 运行摘要
`ingest.py` SHALL 将逐源计数与跳过原因分类写入 `evaluation/reports/ingestion/last_run.json`。

#### Scenario: 摘要字段完备
- **WHEN** 对 fixture 归档（3 条，1 条缺报告）运行一次
- **THEN** 摘要含该源 `scanned: 3` / `candidates: 2` / `skipped: 1`，且 `skipped_by_reason.missing_engine_report: 1`
