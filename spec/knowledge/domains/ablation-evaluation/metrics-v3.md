# 度量 v3 结果产品层指标
<!-- knowledge: capability=metrics-v3 rev=3
     sources=spec/changes/add-metrics-v3-outcome-product-layers,spec/changes/add-diagnostics-aggregation,spec/changes/derive-autonomy-level-metric -->

把运行记录、STATE 快照与告警机械算成业界三层口径（结果层 / 产品层 /
诊断层 + 护栏）的研发质量指标，并支持对历史归档离线回填，是度量字典
v3 的计算底座。

## 规则

- 聚合器输出 v3 四段：`outcome_layer`（结果层）、`product_layer`（产品
  层）、`guardrails`（护栏）、`diagnostics`（诊断层）；v2.1 三段
  （spec_level / period_level / budget_aligned_comparison）照常输出。
- schema 开关：`--schema` 取 `both`（缺省，一次输出 v2.1 + v3 两套）、
  `v2`（仅 v2.1 三段，旧形态逐字节兼容）、`v3`（仅 v3 四段）；旧消费方
  零破坏。
- 结果层字段按臂输出连续量分布 `{n, median, p90, max}`（二元 verdict 仅
  存在于 v2.1 字段）：lead_time、rework_rate、defect_ratio、
  innovation_ratio、autonomous_completion_rate、flow_time_active、
  flow_time_wait、flow_efficiency、flow_wip、flow_distribution；handoff_*
  代理位于 outcome_layer 顶层。
- 自主级别双字段：outcome_layer 并入 `autonomy_level`（{SPEC 名: 级别|
  null}）与 `autonomy_distribution`（按级别计数 + 缺证据类型计数），为
  STATE 级项目字段、不做臂分布，无 STATE 来源即 null；派生口径见
  [自主级别派生指标](autonomy-level.md)。
- 任一输入缺失时该字段为 null，且缺失记录不计入对应分布（缺 tokens 的
  运行不进 tokens 分布的 n）。
- 交接质量代理：handoff_actionability / fidelity / clarity / efficiency
  按 auto-research-loop 评测集设计稿 §2.6.4 的事件定义计算（声明 lint
  拒绝、以「任务不可执行」partial 收工、交付物门缺件、judge 路径修正写
  回、spec-review 否决分类、dispute-judge 唤起、inconclusive 重跑、首写
  前 token 占比、知识页锚点悬空、停滞事件密度等）；handoff_overall 取
  四维几何平均，任一维为 0 则整体为 0，不用算术平均。
- 护栏字段：pseudo_fix_rate 为 `tests/` 或冻结场景目录被改动的运行占比；
  misfix_rate 为环境扰动窗口内启动产品修复 run 的占比。检查机制在场且
  无事件时输出 0.0；检查机制不在场（运行产物无 `tests.diff` 类 diff、
  无 L3 扰动窗口）时输出 null。
- null 纪律：字段不可得输出 null，禁止 0 伪装；报告渲染为「—」由静态
  观测报告侧负责。
- 占位段：product_layer 只有 schema（段存在、指标值恒 null，段内
  status 为元数据注解键而非指标值），接通来源为 L2 隐藏测试与静态分析；
  diagnostics 段输出六个诊断键实值，计算口径见
  [诊断层聚合与阶段成本归因](diagnostics-aggregation.md)。
- 字段名与口径以 `docs/help/reference/metrics-dictionary.md`（v3）为唯一
  字典，字典与实现同步维护；产品层字段标注「P1 接通」。
- 聚合器 `--state` 可选传入 `.fenix/STATE.md` 快照，作为结果层与交接
  代理的事件源之一。
- 归档回填：`backfill_archive.py --fenixd-root <检出>` 只读扫描
  fenix-harness 的 `spec/archive/`、`.fenix/STATE.md`、
  `.fenix/admin_alerts.json`，按 SPEC 聚合结果层字段，产出
  `evaluation/reports/archive_backfill/archive_backfill_metrics.json` 与
  `archive_backfill_report.md`（含结果层字段表与字段覆盖率表）；对外部
  检出零写入。

## 代码锚点

- 主实现：`evaluation/metrics_v3.py`（单源符号 `outcome_layer` /
  `handoff_layer` / `guardrails` / `v3_sections`）、
  `evaluation/backfill_archive.py`（归档回填）
- 接入点：`evaluation/aggregate_metrics.py`（`--schema` 开关、v3 四段
  装配、`--state` 快照入参）
- 消费方：`docs/help/reference/metrics-dictionary.md`（v3 字段字典）、
  静态观测报告（见 [评测静态观测报告](eval-observability-report.md)，
  null 渲染「—」）、`evaluation/reports/archive_backfill/` 回填产物
- 守卫测试：`tests/test_metrics_v3.py`（fixture 契约：
  `tests/fixtures/metrics_v3/{runs,state,fenixd-root}`）；`tests/` 黑盒
  回归防线守住聚合器既有容错契约（见
  [评测工具回归防线](regression-suite.md)）

## 溯源

- 2026-12-31 add-metrics-v3-outcome-product-layers（spec/changes/add-metrics-v3-outcome-product-layers/）：新建能力页——结果层字段与分布口径、交接质量四代理与几何平均、护栏字段 0.0/null 判据、schema 开关与 v2.1 共存、归档回填脚本、度量字典升 v3
- 2026-12-31 add-diagnostics-aggregation（spec/changes/add-diagnostics-aggregation/）：diagnostics 段由占位接通为六键实值，占位规则收窄至 product_layer
- 2026-12-31 derive-autonomy-level-metric（spec/changes/derive-autonomy-level-metric/）：outcome_layer 并入自主级别双字段（autonomy_level / autonomy_distribution），聚合器 --fenixd-root 装载 admin_alerts 接入派生
