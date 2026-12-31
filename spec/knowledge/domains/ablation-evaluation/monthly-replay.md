# 月度回放回归检测
<!-- knowledge: capability=monthly-replay rev=1
     sources=spec/changes/add-monthly-replay-job -->

用当前 harness 定期重跑历史通过的 L1 格子，检验「回放不伤老行为」：按月
确定性抽样、以 baseline 臂回放、对照冻结期望列出回归格并落告警文件。

## 规则

- 月度抽样池是 `data/path2/snapshot_manifest.json` 的 Path 2 池（患者锚点
  唯一事实源）；分层维度用 manifest 现有 `group` 字段（R/A/S），按池内占比
  分配抽样格（缺省 10 格，`--sample` 可覆盖），组间格数差不超过 1。任务族
  分层（web/api/cli/库/跨模块/迁移）待 L1 池扩到 60 格后启用。
- 抽样确定性口径是「同月 + 同池快照」：同一月份重复运行抽到同一组格子；
  报告记录抽中清单与池 manifest 的 sha256，月内池变更（新归档进 manifest）
  后重跑按新池计，报告以 sha256 区分。
- 每格回放前以 `build_sandboxes.py --only <格>` 增量就绪沙箱，已构建的
  格子自动 skip。
- 回放一律经 `run_replay.py --arm baseline --sandbox <spec>` 执行并取其
  冻结尺判定（归档 verification-report.md 场景表 × 重放场景表），不另写
  判定器。
- 回放结果与冻结期望对照列出回归格；era 标注取池 manifest 的
  `anchor_date`/`patient` 字段，患者树时代漂移在报告中显式标注。
- 批次产物落 `evaluation/reports/replay_<YYYY-MM>/`，`alert.json`、
  `report.html`、`metrics.json` 三件同落；`alert.json` 最小 schema 恰六键：
  `month` / `era` / `sampled` / `regressed` / `regressed_n` /
  `generated_at`，无回归时仍落盘、以 `regressed_n=0` 表达。
- 回归经 alert 与报告呈现而非作业失败：作业退出码 0 表示作业完成
  （cron 语义，完成 ≠ 无回归）；单格回放沿用重放调度退出码约定
  （0=判定过，3=判定不过属有效信号，2=infra 失败允许替换重跑一次并标
  rerun）。
- 批次目录因含 `metrics.json` / `report.html` 被 `report_index.py` 目录
  发现自动收录进跨批索引，观测面不感知 replay 批次语义。
- 运行模式：`--dry-run` 只抽样并打印确定性 JSON（month / sampled /
  manifest_sha256），不建沙箱、不回放、不落盘；`--from-runs --runs-dir`
  跳过沙箱与回放，逐格取最新 baseline 运行记录离线判定。
- cron 安装是人工步骤：`evaluation/replay_schedule.md` 提供 cron 行与
  crontab 安装说明，不进代码。

## 关键行为

- 主干链：按月种子分层抽样 → 增量沙箱就绪 → 逐格 baseline 回放 → 冻结尺
  判定 → 批次三件落盘 → 跨批索引自动收录。
- 报告按 `evaluation/reports/replay_template.md` 模板渲染，含抽样清单、
  池 manifest sha256、era、回归清单四类锚点。

## 代码锚点

- 主实现：`evaluation/replay_job.py`；调度说明 `evaluation/replay_schedule.md`
- 单源符号：`pick_sample`（月度种子分层抽样）、`run_replay_cell`（经
  run_replay 执行单格）、`load_record_from_runs`（离线取运行记录）、
  `build_alert` / `write_batch`（批次产物落盘）
- 消费方：`evaluation/run_replay.py`（回放与冻结尺判定出口）、
  `evaluation/build_sandboxes.py`（增量沙箱就绪）、
  `evaluation/report_index.py`（批次目录发现）；池
  `data/path2/snapshot_manifest.json`
- 守卫测试：`tests/test_replay_job.py`（黑盒 CLI 契约用例，经
  tests/conftest.py 的 run_cli fixture 驱动）

## 溯源

- 2026-12-31 add-monthly-replay-job（spec/changes/add-monthly-replay-job/）：新建：月度确定性分层抽样、经 run_replay 的 baseline 回放与冻结尺回归判定、alert.json 六键契约与批次三件落盘、cron 人工安装
