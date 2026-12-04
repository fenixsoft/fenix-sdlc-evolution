# P0 度量字典（fenixd harness 度量学）

> 状态：v1 讨论稿，随 build-ablation-eval-harness SPEC 实现定稿。
> 对应差距：fenixd 无契约违例检出率 / 评审门精度 / 平均实现轮数 / 歧义识别率（Meta-Engineering Harnesses 对照结论第五差距）。

## SPEC 级指标（每次运行记录一格）

| 字段 | 定义 | 来源 |
|---|---|---|
| `first_pass_rate` | 首轮派发即判定过的比例（按臂/任务组分桶） | 运行记录 verdict 序列 |
| `rework_loop_tokens` | 判定不过格的 token 消耗分布（P50/P90） | 运行记录 tokens |
| `rounds` | 实现轮数（派发→判定过经过了多少轮） | daemon 状态转移 |
| `attribution_dist` | 归因分布：product-bug / test-defect / flaky / env 四类计数 | judge 报告 |
| `breaker_rate` | 触发三轮熔断比例 | daemon 熔断记录 |
| `infra_rerun_rate` | infra 失败替换重跑比例 | 运行记录 rerun 标记 |
| `wallclock_p50_p90` | 每格墙钟分布 | 运行记录 |

## 周期级指标（跨 SPEC 聚合）

| 字段 | 定义 | 来源 |
|---|---|---|
| `regression_escape_rate` | 合流后主树回归（下游触碰任务的 P2P 型失败） | 回归闸门记录 |
| `review_gate_precision` | spec-review 拦截中真问题的比例（对照：后续真修改率） | review 台账 |
| `judge_attribution_agreement` | judge 归因与 A 组人工裁决 ground truth 一致率 | 归因校准尺 |
| `knowledge_page_hit` | 实现会话引用知识页且该页规则出现在产出中的比例 | 知识页消费记录 |
| `distill_yield` | 归档蒸馏产页数 / 归档 SPEC 数 | 蒸馏台账 |

## 消融报告口径

1. 主指标：`first_pass_rate`（Path 1）/ `verdict_pass_rate`（Path 2）。
2. 辅指标：`rework_loop_tokens`、`rounds`、`breaker_rate`。
3. 每格双口径：等 token 通过率、等通过率 token（protocol.md §5）。
4. 显著性：配对 bootstrap B=10000，均值差 ≥2 且 CI 不跨零（预注册，不换指标重试）。

## 回填承诺

P0 聚合器（`evaluation/aggregate_metrics.py`）的字段设计同时支持对 593 条历史归档的离线回填（无新实验消耗）：SPEC 级字段从归档报告与台账即可算出，周期级字段需台账时间窗聚合。回填结果作为「历史基线分布」，与未来在线消融同表比较。
