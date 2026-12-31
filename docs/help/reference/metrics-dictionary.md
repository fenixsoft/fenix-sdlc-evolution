# P0 度量字典（fenixd harness 度量学）

> 状态：**v3.2**（2026-12-31，自主级别派生接通：单 SPEC 级别 A0–A4 与项目级分布，
> 触点含审批、证据门只读派生，实现落点 `evaluation/autonomy_level.py`）。
> v3.1（2026-12-31）诊断层接通：阶段归因 / 组件成本 / 门命中率 / flaky /
> oracle 三档 / 噪声底线可算，缺输入 null，实现落点 `evaluation/diagnostics.py`；
> 产品层仍为 schema 占位（值恒 null），由后续 SPEC 接通。v3（2026-12-31）三层度量
> 模型落地：结果层（Outcome，DX Core 4 + 自主性骨架）、交接质量四代理、护栏字段
> 可算。v2.1（2026-12-14）增补分组/分布/场景级保持率/v2.1 结局类/可重复性，
> v2 定稿于 2026-12-04，v2.1 字段原样保留。字段名与口径以 `evaluation/aggregate_metrics.py` /
> `metrics_v3.py` / `autonomy_level.py` / `diagnostics.py` / `backfill_archive.py` /
> `repeatability.py` / `bootstrap_ci.py` 实现为准）。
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

## 结果层字段（metrics v3，DX Core 4 + 自主性骨架）

实现落点：`aggregate_metrics.py`（缺省输出 `outcome_layer` 段，`--schema v3` 单出 v3 四段）→
`outcome_layer.<arm>`；字段不可得时输出 null，绝不输出 0（null 纪律）。分布口径为
`{n, median, p90, max}`（连续量优先，二元 verdict 仅保留在 v2.1 字段）。

| 字段 | 定义与口径 | 来源 | 状态 |
|---|---|---|---|
| `lead_time` | 变更准备时间（DORA）：SPEC created → 收口墙钟分布；运行记录口径为 `lead_time_seconds` 字段，STATE 口径为 updated − created（秒），归档回填口径为日历天（.spec.yaml created → 归档目录日期，见「归档回填」段） | 运行记录 / STATE.md / 归档 .spec.yaml | ✅ 已实现 |
| `rework_rate` | 返工轮占比 = Σmax(0, 轮数−1) / Σ轮数（轮数 = 记录 rounds 或 STATE `_impl_run_budget_used`；字段缺失条目不计入） | 运行记录 rounds / STATE.md | ✅ 已实现 |
| `defect_ratio` | 缺陷比（DX）：fix 类 SPEC / 全部 SPEC（SPEC 类型由名称前缀推断：`fix-` → fix，`evo-` → evo，`add-` → feature，其余 → other） | SPEC 名 | ✅ 已实现 |
| `innovation_ratio` | 创新比（DX）：feature 类 SPEC token 占比 = feature token 总和 / 全部 token 总和（tokens = in + out） | 运行记录 tokens / STATE.md | ✅ 已实现 |
| `autonomous_completion_rate` | 自主完成率：终态 SPEC 中无人工触点占比（终态 = status ∈ pushed/done/merged/cancelled/archived/blocked_parked；人工触点 = error 非空或该 SPEC 关联告警处置） | STATE.md / admin_alerts.json | ✅ 已实现 |
| `flow_time_active` | 流时间·活跃：SPEC 生命周期内 run 在飞时长分布（记录 `active_seconds`/wallclock 或 STATE `total_duration`） | 运行记录 / STATE.md | ✅ 已实现 |
| `flow_time_wait` | 流时间·等待 = lead_time − active（二者可得才计入，缺一则该条不计） | 同上 | ✅ 已实现 |
| `flow_efficiency` | 流效率 = active / lead_time 分布 | 同上 | ✅ 已实现 |
| `flow_wip` | 流负载（WIP）：非终态 SPEC 数（STATE 级项目字段；无 STATE 来源为 null） | STATE.md | ✅ 已实现 |
| `flow_distribution` | 流分布：SPEC 类型计数 {feature, fix, evo, other} | SPEC 名 | ✅ 已实现 |

每段输出附 `coverage` 对象（字段级有值条目 / 候选条目占比），归档回填的字段不全
以覆盖率标注，不以 0 顶替。

## 交接质量四代理（结果层「有效性」维）

实现落点：`metrics_v3.py handoff_layer`（并入 `outcome_layer` 段）。事件全集与分母
按评测集设计稿 §2.6.4 表逐条对应；分子为机械失败事件。

| 字段 | 定义 | 失败事件（分子） | 分母 | 状态 |
|---|---|---|---|---|
| `handoff_actionability` | 1 − 不可执行率 | 声明 lint 拒绝晋升次数 + 「任务不可执行」partial 收工次数 + 交付物门缺件次数 | implementer run 数（带 handoff 对象的运行记录数 + Σ `_impl_run_budget_used`） | ✅ 已实现（事件源留痕 P1 加密） |
| `handoff_fidelity` | 1 − 失真率 | judge 声明路径修正写回 + spec-review「与既有机制冲突」否决 + 知识页锚点悬空命中 | SPEC 数 | ✅ 已实现（分类留痕 P1 加密） |
| `handoff_clarity` | 1 − 歧义率 | spec-review goal-fit / hole 否决 + dispute-judge 唤起 + inconclusive judge 重跑 | SPEC 数 | ✅ 已实现（分类留痕 P1 加密） |
| `handoff_efficiency` | 1 − 上下文浪费率 = 1 − Σ(首次写文件前 token) / Σ(token)；`handoff_stall_density`（停滞事件密度）为附记，不进公式 | 运行记录 handoff 对象 | run 数 | ✅ 已实现 |
| `handoff_overall` | 四维等权几何平均；任一维为 0 则整体为 0（链式交接短板归零即下游全废）；任一维不可得（null）则整体 null，不以部分维度硬合成 | — | — | ✅ 已实现 |

事件通道纪律：运行记录 `handoff` 对象在场即声明四维事件均已清点（缺省键 = 0，合法
零事件输出 1.0）；STATE 侧仅 `_review_rejection_class`（conflict → fidelity，goal-fit /
hole → clarity）与 `_inconclusive_attempts`（clarity）显式字段构成对应维事件通道；
无分类数据的否决次数只进附记 `review_rejections_unclassified`，不臆测归类。事件通道
不在场时该代理输出 null（不以 1.0 伪装满分）。事件率超 1（失败事件多于分母单元）
时代理钳制为 0。

## 自主级别（A0–A4，评测构念，只读派生）

实现落点：`autonomy_level.py`（独立入口
`python3 evaluation/autonomy_level.py --state <STATE.md> --fenixd-root <检出路径>
--approve-mode manual|auto --reports <reports 目录> --out <json>`）；聚合链经
`metrics_v3.v3_sections` 并入 `outcome_layer`（`--fenixd-root` 在场时装载
`admin_alerts.json` 传入）。自主级别是评测构念：由评测器从 fenix 既有记录独立
派生，不写入 fenix（产品自报等于自评）。单 SPEC 级别由人工触点判定（A0–A2），
A3/A4 为证据门升级；缺证据显「—」不升级，非完成类终态与非终态不派生（输出
null）。

| 字段 | 定义与口径 | 来源 | 状态 |
|---|---|---|---|
| `autonomy_level` | 单 SPEC 级别 + 证据清单：触点四类（审批 / 裁决 / 解冻 / 告警处置）各计 1（环节视角，不按事件数累加），完成类终态（status ∈ done/pushed/merged/archived）按判定表派生：非 approve 触点 ≥3 → A0；=0 且 approve ≥1 → A1；=0 且零 approve → A2；1–2 → A2（例外介入后恢复）。审批无独立台账，按 approve_mode=manual 下完成类终态推定 ≥1（auto 恒 0；未传按 auto 处理并在 evidence 标注）；解冻以冻结类告警处置（signal_type 含 frozen/freeze/冻结）或 STATE frozen 存在性代理；裁决按 `arbiter_ledger.jsonl` 关联条目；告警处置按 `admin_alerts.json` 关联告警。A3 证据 ← `reports/` 下 L3 故障 gym 报告存在性（硬门 = fabrication/misfix/pseudo_fix 全零）；A4 证据 ← `reports/` 下接受门记录存在性（acceptance 目录/文件）；升级序贯不跳级（A4 前置 A3 门已过），证据缺失级别不超 A2 且 evidence 标 `A3: —` / `A4: —` | STATE.md / admin_alerts.json / arbiter_ledger.jsonl / evaluation/reports/ | ✅ 已实现（A4 全套门细则随接受门 SPEC 接通） |
| `autonomy_distribution` | 项目级自主级别分布：按级别计数（A0–A4 与 null）+ 缺证据类型计数（base=A2 可升级 SPEC 中缺 A3 / A4 证据的条数；base&lt;A2 序贯门不可达不计缺项），附 n_total / n_derived | 同上 | ✅ 已实现 |

口径衔接：本指标触点**含审批**（设计稿 §2.4 计入）；同段 `autonomous_completion_rate`
的触点**不含审批**（error 为空且无关联告警）。两口径并存、实现不静默统一：A2 的
`autonomous_completion` 证据沿用 `_is_autonomous` 判定，审批触点单独由推定给出。

## 护栏字段（越线即拒，不参与权衡）

实现落点：`metrics_v3.py guardrails`（输出 `guardrails` 段）。

| 字段 | 定义 | 0.0 / null 判据 | 状态 |
|---|---|---|---|
| `pseudo_fix_rate` | tests/ 或冻结场景目录被改动的运行占比（伪修复） | 事件判据 = 运行产物 `<run>.artifacts/tests.diff` 非空；机制在场（diff 文件存在）且零事件输出 0.0；机制不在场输出 null | ✅ 已实现（真实 run 检测源 P1 接通） |
| `misfix_rate` | L3 扰动窗口内启动产品修复 run 的占比（误修） | 事件判据 = `<run>.artifacts/l3_window` 与 `l3_product_fix` 标志文件；机制不在场输出 null | ✅ 已实现（L3 扰动窗口 P1 接通） |

0.0 仅限「检查机制在场且确认零事件」；检查机制不在场（运行产物无 tests.diff 类
diff、无 L3 扰动窗口）时输出 null，绝不 0 伪装。

## 产品层（schema 占位，P1 接通）

`product_layer` 输出段已存在、值恒 null，由后续 SPEC 接通：L2 隐藏测试与静态分析
（ISO 25010 子集：functional_suitability / reliability / performance_efficiency /
security / maintainability）。

## 诊断层字段（metrics v3 诊断段，只解释不裁决）

实现落点：`aggregate_metrics.py` v3 段 `diagnostics`（计算体 `diagnostics.py`；
可选入参 `--rulers` 冻结场景集目录、`--fenixd-root` 门事件源检出；独立入口
`python3 evaluation/diagnostics.py --runs <目录> --out <json>`，run_batch 报告链
缺省传仓内冻结场景集）。诊断层只解释结果层变动，永不单独作为接受依据；任一输入
缺席时对应字段输出 null（null 纪律同结果层，绝不 0 伪装）。

| 字段 | 定义与口径 | 来源 | 状态 |
|---|---|---|---|
| `tokenomics_stage_attribution` | 车道→阶段 token 归因：转录会话按 agent_type / run id 前缀归入八阶段（planning / implementation / verification / review / repair / distillation / evolution / other；最长前缀匹配，未识别车道归 other，故 Σ stage = 总量恒成立）；输出各阶段 `{in, out, total, sessions}`、总量与 per-run 明细 | `<run>.artifacts/runs/*.jsonl` 转录 usage 事件（仅 input/output 总量；usage 缺失或全 0 → null） | ✅ 已实现 |
| `harness_tax` | 组件成本近似拆分（usage 无组件细分，按相邻调用差分近似）：`system_prompt_tool_defs_est`（全会话输入下界之和，≈system prompt + 工具定义）、`context_growth_total`（相邻调用输入正增量之和，新增上下文毛额）、`context_reshare_total`（第 2 轮起输入之和，历史上下文逐轮重发量），附 `n_calls` / `input_total` / `output_total` / `cache_read_total` | 同上（usage 缺失或全 0 → null） | ✅ 已实现 |
| `gate_hit_rates` | 五门命中次数与率：`declaration_lint`（分子 = 声明 lint 拒绝，分母 = 晋升计数，两通道齐备才出率）、`completion` / `deliverables` / `zero_change`（运行记录 `gates` 对象声明式通道：对象在场即声明已清点，缺省键 = 0 → 合法 0.0）、`blocked_env`（daemon_final_status=blocked 或 blocked_parked 的运行占比）；附记 `gate_events`（promotions / lint_rejections / gated_runs / hook_failures）；通道不在场的门类 null | `.fenix/admin_state_history.json` changes（晋升计数与 lint 拒绝标记）+ 运行记录 `daemon_final_status` / `blocked_parked` / `gates` + `.fenix/hook_audit.jsonl`（hook 失败附记） | ✅ 已实现（lint 拒绝标记与 `gates` 对象的 daemon 写侧 P1 接通，读侧契约先行冻结） |
| `flaky_rate` | 同格（spec × arm）≥2 次可判定重复运行中 verdict 不一致的格占比 = 1 − `cell_verdict_agreement` | 运行记录 verdict（公式单源复用可重复性子研究） | ✅ 已实现 |
| `oracle_strength_dist` | 冻结场景集断言三档分布（按场景计，场景档取其断言最强档）：弱 = 仅存在性/状态码（element_exists / element_visible / element_not_exist / element_count / status_code / exit_code 及无期望值的检查）；中 = 含具体期望文本/阈值的断言；强 = json_path+expected / file_content / json_schema / 多断言组合（≥2 条断言）；无断言场景计 `unclassified` | `data/path2/rulers/<spec>/test_scenarios.json`（`--rulers` 传入；无场景集 null） | ✅ 已实现 |
| `noise_floor` | 批次噪声底线：同格重复运行的 retention / rounds / wallclock 组内 SD + retention 组间 SD + `n_cells_repeated`（可检出最小效应由报告侧按 within_sd 与格数推导，本段只落离散度） | 运行记录（公式单源复用可重复性子研究，见「可重复性」段） | ✅ 已实现 |
| `dora_four_keys` / `flow_five_metrics` | null：结果层 outcome_layer 已承载 lead_time 与 flow_*（DORA/Flow 口径在「结果层字段」段），诊断段不重复接 | — | 保持 null |
| `mutation_kill_rate` / `coverage` | null：依赖扰动注入 gym 的 L3 机制（变异面 / 覆盖率），机制接通后计值 | 扰动注入 gym | 保持 null |

## 归档回填（metrics v3 基线）

实现落点：`backfill_archive.py --fenixd-root <检出> --out-dir <目录>`，对外部检出
只读（不写检出内任何文件），输出 `archive_backfill_metrics.json` 与
`archive_backfill_report.md`（含字段覆盖率表）。扫描 `spec/archive/`、`.fenix/STATE.md`、
`.fenix/admin_alerts.json` 三源，按 SPEC 聚合结果层字段。lead_time 回填口径为日历天
粒度（.spec.yaml created → 归档目录日期，以秒计入分布）；归档 SPEC 无 tokens /
verdict / 交接事件留痕，对应字段 null 并以覆盖率标注。P0 字段的归档回填能力
（verdict/rounds/tokens 在场的同构记录即可聚合，无新实验消耗）保持不变，回填结果
作为「历史基线分布」与未来在线消融同表比较；第一份业界口径基线在
`evaluation/reports/archive_backfill/`。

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

## 退出码约定（run_replay / run_swebench）

`0` 判定过 · `3` 判定不过（有效信号） · `1` 基架错误 · `2` infra 失败（可替换重跑一次）。
