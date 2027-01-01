# 评测集灵敏度特异性检验
<!-- knowledge: capability=meta-eval-batch rev=1
     sources=spec/changes/run-meta-eval-sensitivity-batch -->

对评测集本身做体检：以 5 个已知坏变体与 2 个无关改动臂检验「该动的
时候动、不该动的时候不动」的分辨能力，产出预注册方向 × 实测效应表。

## 规则

- 预注册先于运行：`evaluation/meta_eval/preregister.yaml` 在任何 meta-eval
  运行记录产生前提交，冻结每臂 × 指标的预期方向与最小效应；提交后不得
  修改预期，运行期新观察写进报告「探索性观察」节，报告不能被事后挑选。
- 臂构成：灵敏度臂 5 个坏变体——新增 3 个（wo_blocked_env_gate 关
  blocked-env 后置降级、weak_oracle_planner 断言强度与场景覆盖弱化、
  wo_completion_gate 关任务书完成度门），复用 2 个（wo_verify_engine /
  wo_attribution，权威定义与幂等记录仍在 evaluation/arms/arms.yaml，
  meta_eval_arms.yaml 仅按批次视角引用）；特异性臂 2 个（prompt_cosmetic
  / log_format），只改提示词同义词措辞与日志 JSON 键序，零逻辑变更。
- 抽样与配对：抽样域为 P1 baseline 已覆盖的 30 格（R/A/S 各 10），分层抽
  20 格（R7/A7/S6，种子 42，组内按格名升序洗牌取前 k，可复现）；baseline
  同格复用 P1 记录不重跑，格值 = 该格全部 baseline 重复的均值。
- 臂生效性探针：每臂冒烟 1 格探针格（P1 30 格中 wallclock 中位最短的
  R/A 组格），`arm_probe.json` 每臂记 `mechanism_disabled: true` 或明确
  失败原因；探针通过后才开始全臂阶段。
- 双向幂等：每个新 patch 在钉扎检出（fenixd-eval-pinned，基点与 P1
  baseline 同一）的临时 worktree 上过「正向 check → 应用 → 已应用反向
  check → 还原 → 再正向」校验，sha256 登记于 meta_eval_arms.yaml 头注释。
- 统计判定：配对 bootstrap（B=10000、seed=42，沿用 bootstrap-statistics
  口径）；显著 = 配对均值差 |Δ| ≥ min_effect 且 95% CI 不跨零；每臂每
  指标的最小效应在预注册表冻结（如 retention 0.02、defect_escape 0.05、
  gate_completion_hits 1 绝对计数）。
- 报告契约：`meta_eval_p0_report.md` 给出预注册方向 × 实测效应表（每臂 ×
  指标：direction / min_effect / Δ / 95% CI / n_pairs / significant /
  verdict）与逐格 verdict 可判定性清单；被测格全部落在 P1 baseline 30 格
  域内且不少于 20 格，不允许摘要截断。
- 特异性判定：特异性臂任一指标显著移动（方向任意）= 评测集对无关改动
  过敏（特异性失败）。

## 关键行为

- 运行器五阶段可独立调用：plan（分层抽样生成批次计划）→ probe（逐臂
  串行探针）→ full（委托 run_batch.py：并发调度、断点续跑、infra 格重跑
  一次）→ metrics（配对 bootstrap 聚合）→ report（渲染报告）；`run`
  子命令一键编排。
- 臂适用集：wo_attribution 仅 R/A 组适用，S 组格对该臂记 skipped（臂
  适用集约束，非缺口）。
- 通道缺口 null 纪律：handoff_* 与 gates 声明通道在 P1 era 记录两侧均
  不在场时输出 null，不进显著性判定（方向仍按预注册登记，供通道接通后
  复核）；配对格数 < 2 的指标同样输出 null 不判定。
- 预算与分批：预算 $300–400；超支按臂分批推进（探针臂优先、格序按 P1
  wallclock 中位升序），已执行子集先行出报告并在显著位置注明分批状态，
  余量由后续 run 按同一预注册补齐。

## 代码锚点

- 主实现：`evaluation/meta_eval/run_meta_eval.py`
- 数据与契约：`evaluation/meta_eval/preregister.yaml`、
  `evaluation/meta_eval/meta_eval_arms.yaml`（7 臂批次视图 + 幂等记录）、
  `evaluation/arms/*.patch`（patch 本体）
- 校验工具：`evaluation/meta_eval/check_patch_idempotency.py`
- 消费方：`evaluation/reports/meta_eval_p0/`（arm_probe.json、
  meta_eval_p0_metrics.json、meta_eval_p0_report.md）、
  `docs/help/guides/ablation-protocol.md` meta-evaluation 章节
- 守卫测试：`tests/test_meta_eval.py`

## 溯源

- 2027-01-01 run-meta-eval-sensitivity-batch（spec/changes/run-meta-eval-sensitivity-batch/） — 新建：评测集灵敏度与特异性 P0 首批实验（7 臂 × 分层 20 格），确立预注册先于运行、臂生效性探针、双向幂等校验、配对 bootstrap 判定与报告契约
