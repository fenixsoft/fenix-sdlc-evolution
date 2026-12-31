## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 full；依赖：add-l2-featurebench-derivation。执行时机：立即。

## Goals

- 幂等、可配置、带时代风险标记

## Decisions

- D1 只产候选清单，入集仍走人工审阅（人工步骤）
- D2 退役依据 = benchmark_audit 结果；松耦合：报告路径由 `ingest_config.yaml` 配置（缺省 `evaluation/reports/benchmark_audit/health.json`，以 add-benchmark-audit-cadence 实际交付为准），报告缺失或该 SPEC 未实现时退役阶段跳过并在摘要计 `skipped_by_reason.audit_unavailable`，不报错
- D3 era_flags 最小集：`has_frozen_scenarios`（归档 SPEC 是否含 `specs/*/spec.md` 冻结 WHEN/THEN）、`has_engine_report`（缺引擎报告者不产候选，计入跳过）、`spec_created`（取归档 `.spec.yaml` `created`，口径同 `evaluation/backfill_archive.py`）
- D4 L2-A 源只读 `data/l2a/l2a_manifest.json` 现成清单（add-l2-featurebench-derivation 产物，仅含三端验证 valid 任务），幂等键 = `task_id` + `base_commit`（患者提交）；manifest 缺失时报错退出，不现场重派生（派生职责留在 07 号 SPEC）
- D5 退役规则：候选命中审计报告的不可解/需修复条目 → 标 `retired: true` 并附审计报告引用；退休条目保留在清单中不删除（版本化，人工审阅定夺）
- D6 外部检出只读：`--fenixd-root` 指向的 fenixd 检出全程只读（沿用 `evaluation/backfill_archive.py` 的 D4 纪律）；候选与摘要只落本仓库 `data/l1/` 与 `evaluation/reports/ingestion/`；不向 `spec/knowledge/`、`_inbox/` 写任何评测任务内容（污染防火墙）
- D7 幂等存储：`data/l1/l1_candidates.json` 为全量清单文件，候选 ID（archive 源 = spec 名，l2a 源 = task_id + base_commit）唯一；重复运行重写后 ID 集不变
- D8 `last_run.json` 字段：`sources[]`（每源 `scanned` / `candidates` / `skipped`）、`skipped_by_reason` 分类计数（如 `missing_engine_report` / `audit_unavailable` / `manifest_missing`）、`started_at` / `finished_at`、`fenixd_root`、`config_fingerprint`

## Risks

- 归档格式漂移 → 容错解析 + 跳过计数
