# 评测任务自动摄入
<!-- knowledge: capability=task-ingestion rev=1
     sources=spec/changes/add-eval-task-ingestion-pipeline -->

把 fenixd 归档与 L2-A 派生产物自动折叠为 L1 候选全量清单，让评测集能低成本长出新任务；管线止于候选，入集由人工审阅定夺。

## 规则

- **双任务源**：`archive` 源扫描 fenixd 归档检出产出 L1 候选，候选门槛是归档带引擎报告（`verification-report.md` 或 `engine_report.json`），缺报告者不产候选、计入跳过 `missing_engine_report`。`l2a` 源直接读 `data/l2a/l2a_manifest.json` 现成清单产出 L2-A 候选，不现场重派生（派生职责在 L2 特性任务自动派生管线）；manifest 缺失时报错退出（退出码 2），摘要计 `manifest_missing`。
- **幂等**：`data/l1/l1_candidates.json` 为全量清单文件。候选 ID：archive 源 = spec 名（患者提交记入候选），l2a 源 = `task_id` + `base_commit` 幂等键。同源重复运行重写清单后候选 ID 集合不变。
- **时代风险标记**：每条候选带 era_flags 三键：`has_frozen_scenarios`（归档 SPEC 是否含 `specs/*/spec.md` 冻结 WHEN/THEN）、`has_engine_report`、`spec_created`（取归档 `.spec.yaml` 的 `created`，口径同 `evaluation/backfill_archive.py`）。
- **退役标记**：`--retire` 依据 benchmark_audit 报告（路径由 `evaluation/ingest_config.yaml` 配置，缺省 `evaluation/reports/benchmark_audit/health.json`）。候选命中审计报告的不可解/需修复条目 → 标 `retired: true` 并附审计报告引用；退役条目保留在清单中不删除（版本化，去留由人工审阅定夺）。报告缺失时退役阶段整体跳过，摘要计 `skipped_by_reason.audit_unavailable`，退出码 0，不判失败。
- **入集人工审阅**：管线只产候选清单，候选进入正式评测集必须经人工审阅，无自动入集通道。
- **只读与污染防火墙**：`--fenixd-root` 指向的外部 fenixd 检出全程只读；候选与摘要只落本仓库 `data/l1/` 与 `evaluation/reports/ingestion/`；评测任务内容不写入 `spec/knowledge/` 与 `_inbox/`。
- **刷新节律**：`ingest_config.yaml` 的 `refresh_cadence_days` 配置刷新节律（缺省 90 天季度级）；距 `last_run.json` 的 `finished_at` 超过节律天数时，候选清单标记 `refresh_due: true`。
- **运行摘要**：每次运行把逐源计数（`scanned` / `candidates` / `skipped`）、`skipped_by_reason` 分类计数、`started_at` / `finished_at`、`fenixd_root`、`config_fingerprint` 写入 `evaluation/reports/ingestion/last_run.json`。

## 关键行为

- CLI 入口：`--source archive --fenixd-root <path>`、`--source l2a [--manifest <path>]`、`--retire`、`--validate`（配置自检，rc=0）；缺 `--source` 或参数非法退出码 2。
- 配置键面即契约面：`evaluation/ingest_config.yaml` 覆写 `evaluation/ingest.py` 内建缺省配置。

## 代码锚点

- 主实现：`evaluation/ingest.py`
- 配置载体：`evaluation/ingest_config.yaml`
- 输入：`data/l2a/l2a_manifest.json`（l2a 源上游清单）、fenixd 归档检出（外部只读）
- 产物：`data/l1/l1_candidates.json`（L1 候选全量清单）、`evaluation/reports/ingestion/last_run.json`（运行摘要）
- 守卫测试：`tests/test_ingest.py`

## 溯源

- 2026-12-31 add-eval-task-ingestion-pipeline（spec/changes/add-eval-task-ingestion-pipeline/）：新增能力页，落地归档/L2-A 双源摄入、幂等候选清单、era_flags 时代风险标记、退役标记、刷新节律与运行摘要规则。
