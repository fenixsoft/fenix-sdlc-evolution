## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 full；依赖：add-metrics-v3-outcome-product-layers,add-eval-observability-report。执行时机：立即。

## Goals

- 抽样按月确定
- 回归清单可追溯

## Decisions

- D1 告警文件落 `evaluation/reports/replay_<YYYY-MM>/alert.json`，最小 schema（观测面与告警消费方的稳定契约）：
  `{"month": "YYYY-MM", "era": "<池 manifest anchor_date 区间标注>", "sampled": ["<spec>", ...], "regressed": ["<spec>", ...], "regressed_n": <int>, "generated_at": "<ISO8601>"}`
  批次目录同时落 `report.html` 与 `metrics.json`，使 `report_index.py` 的目录发现（判据：目录内含 metrics.json 或 report.html）把 `replay_<YYYY-MM>` 自动收录进跨批索引——「被看见」通道由观测面 v1 报告链承接；alert.json 的专门告警消费属观测面 v2 发布门面板（设计稿 §12.4），不在本 SPEC 范围。
- D2 cron 安装是人工步骤。
- D3 抽样池与分层：月度抽样池 = `data/path2/snapshot_manifest.json` 的 Path 2 池（现 30 格，源自 fenixd 主树 629 归档扫描）；分层维度用 manifest 现有 `group` 字段（R/A/S）按池内占比分配 10 格——任务族分层（web/api/cli/库/跨模块/迁移）待 L1 池扩到 60 格后再启用（设计稿「L1 归档重放」）；月度作业运行前以 `build_sandboxes.py --only <抽中格>` 增量沙箱就绪（已构建自动 skip）。
- D4 复用而非重造：`replay_job.py` 经 `run_replay.py --arm baseline --sandbox <spec>` 执行回放并取其冻结尺判定（归档 verification-report.md 场景表 × 重放场景表），不重写判定器；era 标注取池 manifest 的 `anchor_date`/`patient` 字段。
- D5 确定性口径：抽样确定性以「同月 + 同池快照」为前提——报告记录抽中清单与池 manifest 的 sha256；月内池变更（新归档进 manifest）后重跑按新池计，报告以 sha256 区分。

## Risks

- 患者树时代漂移 → 报告标 era 风险（era 取池 manifest `anchor_date`，见 D4）
