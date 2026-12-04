# P0 度量聚合
<!-- knowledge: capability=metrics-aggregation rev=1
     sources=spec/changes/build-ablation-eval-harness -->

把带臂标签的运行记录聚合成 SPEC 级 / 周期级 P0 指标，并给出跨臂预算对齐
双口径，是消融报告的数据底座。

## 规则

- SPEC 级 P0 字段：first_pass_rate（首轮判定过占比）、rework_loop_tokens
  （判定不过格的 token 分布）、attribution_dist（归因分布，取自运行记录
  scenario_results）、breaker_rate（熔断占比）。
- 周期级计数：运行总数 / infra 失败数 / rerun 数。
- 预算对齐双口径必出：等 token 预算下的通过率、等通过率下的 token，两
  口径都入报告。
- 对空 runs 目录必须退出码非 0 并输出明确错误，不产出静默空指标。
- 坏记录容错：单条记录必填字段缺失或非法（verdict 须为非空字符串）时跳过
  该记录并 stderr 警告，不静默计入 total_runs、不产生 unknown 幽灵臂桶。
- P0 字段名与口径以 `docs/help/reference/metrics-dictionary.md` 为唯一
  字典，字典与实现同步维护。
- 输入 `--runs <目录> --out <json>`；聚合结果按臂分桶。

## 代码锚点

- 主实现：`evaluation/aggregate_metrics.py`
- 单源符号：`load_runs`（记录装载与必填校验）、`record_defect`（坏记录
  判定）、`spec_level`（SPEC 级指标）、`budget_aligned_comparison`
  （预算对齐双口径）
- 消费方：`docs/help/reference/metrics-dictionary.md`（字段字典）与消融
  报告口径；输入 `evaluation/runs/*.json`
- 守卫测试：SPEC 验收场景（spec/changes/build-ablation-eval-harness/specs.md
  场景 6）与验证链 aggregate-* 场景（同目录 verification-report.md）及修复
  探针（.fenix/verify-evidence/build-ablation-eval-harness/probe_aggregate_result.json）

## 溯源

- 2026-12-04 build-ablation-eval-harness（spec/changes/build-ablation-eval-harness/） — 新建：P0 指标集、预算对齐双口径、空目录与坏记录容错语义；字段字典同步定稿于 docs/help/reference/metrics-dictionary.md
