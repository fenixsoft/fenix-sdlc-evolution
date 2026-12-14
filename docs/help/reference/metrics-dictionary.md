# P0 度量字典（fenixd harness 度量学）

> 状态：**v2.1**（2026-12-14，P1 baseline 前置增补：分组/分布/场景级保持率/v2.1 结局类/可重复性；
> v2 定稿于 2026-12-04。字段名与口径以 `evaluation/aggregate_metrics.py` / `repeatability.py` / `bootstrap_ci.py` 实现为准）。
> 对应差距：fenixd 无契约违例检出率 / 评审门精度 / 平均实现轮数 / 歧义识别率（Meta-Engineering Harnesses 对照结论第五差距）。

## SPEC 级指标（每次运行记录一格；聚合器按臂分桶输出）

实现落点：`aggregate_metrics.py --runs <目录> --out <json>` → `spec_level.<arm>`。

| 字段 | 定义与口径 | 来源 | P0 状态 |
|---|---|---|---|
| `first_pass_rate` | 首轮判定过占比 = verdict=pass 的运行 / 有效运行总数（verdict∈{pass,fail} 且非 infra——verdict 以 infra 开头或 timed_out=true 的 infra 类记录剔除）；rerun 记录不进首轮口径 | 运行记录 verdict | ✅ 已实现 |
| `rework_loop_tokens` | 判定不过格的 token 分布，输出 `{n, median, sum}`（token = tokens.in+tokens.out；无 token 字段的记录不计入；判定不过 = verdict=fail 且非 infra） | 运行记录 tokens | ✅ 已实现 |
| `rounds` | 实现轮数（STATE.md `_impl_run_budget_used`） | 运行记录 rounds | ✅ 已实现（记录内嵌；聚合分布 P1） |
| `attribution_dist` | 归因分布 = `scenario_results` 中 frozen/replay 两维场景状态计数（键形态 `frozen:pass`/`replay:fail`）。注：wo_attribution 臂关闭四分类后，SPEC 级归因分布的尺是场景状态分布；四分类归因一致率走周期级 `judge_attribution_agreement`（A 组校准尺） | 运行记录 scenario_results | ✅ 已实现 |
| `breaker_rate` | 熔断占比 = daemon_final_status=blocked 或 error 字段非空的运行占比 | 运行记录 daemon_final_status / error | ✅ 已实现 |
| `infra_rerun_rate` | infra 失败替换重跑比例（记录 rerun 标记；周期级 `rerun_count` 并行输出） | 运行记录 rerun | ✅ 已实现（周期级计数） |
| `wallclock` | 每格墙钟（秒） | 运行记录 | ✅ 已实现（v2.1 聚合分布 `{n, median, p90, max}`） |
| `group_breakdown` | 按 R/A/S 组的首轮通过率与格数（R 组时代风险高，须分层解读） | 运行记录 group | ✅ v2.1 |
| `scenario_retention_mean` | 场景级保持率 = 1 − 回归场景数/期望 pass 数，按臂均值（verdict 可判定格）；连续量，功效高于二元 verdict | 运行记录 frozen_pass_n / regressed_scenarios | ✅ v2.1 |
| `rounds` / `tokens` 分布 | `{n, median, p90, max}`（tokens = in+out；无 token 的格不计） | 运行记录 | ✅ v2.1 |
| `blocked_parked` | blocked 连续停靠达宽限收口（有效结局，非 infra；协议 §3.7） | 运行记录 blocked_parked | ✅ v2.1 |
| `ruler` | 冻结尺元数据：`inferred_all_pass` / `frozen_set_n` / `executed_n` / `consumed_n` / `status_source`（engine_report.json 或 verification-report.md） | 运行记录 ruler | ✅ v2.1 |
| `load1_start` | 格起跑时宿主 load1（跨臂比较高负载窗口剔除/分层） | 批次账本 | ✅ v2.1 |

## 预算对齐双口径（跨臂统一视点）

实现落点：`aggregate_metrics.py` → `budget_aligned_comparison`。

| 字段 | 定义与口径 | P0 状态 |
|---|---|---|
| `token_budget_global_p50` | 统一预算 B = 全部臂有效格 token 的全局中位数 | ✅ 已实现 |
| `pass_rate_at_equal_token` | 各臂 token ≤ B 的格子通过率（等 token 预算下的通过率） | ✅ 已实现 |
| `cost_per_pass` | 各臂总 token / 通过格数（等通过率方向的成本端点口径） | ✅ 已实现 |
| （HoH 样式对照） | HoH@2 64.84@5.67M vs 朴素三遍 58.24@6.33M——两口径并陈不互相替代 | 口径参照 |

## 周期级计数（跨格聚合，P0 已实现部分）

实现落点：`aggregate_metrics.py` → `period_level`。

| 字段 | 定义 | P0 状态 |
|---|---|---|
| `total_runs` | runs 目录有效运行记录总数 | ✅ 已实现 |
| `infra_failures` | 超时收口运行数（timed_out=true） | ✅ 已实现 |
| `rerun_count` | rerun 标记运行数 | ✅ 已实现 |
| `verdict_pass` / `verdict_fail` | 判定过/不过运行数 | ✅ 已实现 |
| `verdict_ruler_mismatch` | 重放执行 ID 与冻结集零交集（引擎未消费冻结集）——不进通过率分母，须排查 | ✅ v2.1 |
| `verdict_ruler_invalid` / `verdict_framework_error` | 尺子无效 / 判定器无法产出 | ✅ v2.1 |
| `blocked_parked` | blocked 停靠收口运行数 | ✅ v2.1 |
| `daemon_final_status_dist` | daemon 终态分布（done / blocked / bug-found / testing…） | ✅ v2.1 |

## 可重复性（噪声底线，P1 子研究，协议 §5.3）

实现落点：`evaluation/repeatability.py --runs <目录> --out <json>`。

| 字段 | 定义 |
|---|---|
| `cell_verdict_agreement` | 同格（spec × arm）≥2 次非 rerun 有效运行中 verdict 全一致的格占比（格级噪声底线） |
| `retention_within_sd` | 场景级保持率的组内标准差均值（同格重复间的离散） |
| `retention_between_sd` | 场景级保持率的组间标准差（格间差异；与 within 对照得信噪比） |
| `rounds_within_sd` / `wallclock_within_sd` | 同格重复间 rounds / 墙钟的组内标准差均值 |
| `n_cells_repeated` / `n_runs` | 有重复的格数 / 参与运行数 |

## 周期级指标（台账驱动，P1 接通——字段契约先行冻结）

| 字段 | 定义 | 数据源（待接） |
|---|---|---|
| `regression_escape_rate` | 合流后主树回归（下游触碰任务的 P2P 型失败） | 回归闸门记录 |
| `review_gate_precision` | spec-review 拦截中真问题的比例（对照：后续真修改率） | review 台账 |
| `judge_attribution_agreement` | judge 归因与 A 组人工裁决 ground truth 一致率 | 归因校准尺（arbiter_ledger / dispute_audits） |
| `knowledge_page_hit` | 实现会话引用知识页且该页规则出现在产出中的比例 | 知识页消费记录 |
| `distill_yield` | 归档蒸馏产页数 / 归档 SPEC 数 | 蒸馏台账 |

## 消融报告口径

0. 判定框架（v2.1）：**拆机制**用消融规则（下 1–4）；**重构类改动**（agent prompt 等）用非劣性规则——配对差值 95% CI 下界 > −N 点（初始 N=5）+ 连续辅指标改善 + 校验驳回绊线（协议 §5.2）。
1. 主指标：`first_pass_rate`（Path 1）/ 冻结 pass 集保持率（Path 2，运行记录 verdict）。
2. 辅指标：`rework_loop_tokens`、`rounds`、`breaker_rate`。
3. 每格双口径：`pass_rate_at_arm_p50_budget`（spec_level 臂内 p50 预算口径；顶层统一预算 B 版本为 `pass_rate_at_equal_token`）、`cost_per_pass`（protocol §5）。
4. 显著性：配对 bootstrap B=10000、种子 42，均值差 ≥2 且 CI 不跨零（预注册于
   `bootstrap_ci.py` 文件头，不换指标重试）。

## 回填承诺

P0 聚合器（`evaluation/aggregate_metrics.py`）的字段设计同时支持对 593 条历史归档的离线
回填（无新实验消耗）：verdict/rounds/tokens 字段在场的同构记录即可聚合（SPEC 级字段从
归档报告与台账算出），周期级字段需台账时间窗聚合。回填结果作为「历史基线分布」，与未来
在线消融同表比较。

## 退出码约定（run_replay / run_swebench）

`0` 判定过 · `3` 判定不过（有效信号） · `1` 基架错误 · `2` infra 失败（可替换重跑一次）。
