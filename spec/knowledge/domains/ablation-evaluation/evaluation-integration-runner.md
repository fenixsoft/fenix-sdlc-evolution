# 评测集集成运行器
<!-- knowledge: capability=evaluation-integration-runner rev=1
     sources=spec/changes/add-evaluation-integration-runner -->

一条命令把 L1 归档重放 / L2 需求卡 / L3 扰动 gym 三层 × 两臂串成一次完整
评估，依次驱动各层执行器并经度量 v3 聚合、静态报告与运行库写入收口，
预算护栏与层失败隔离保证部分缺席也能出报告。

## 规则

- 单命令集成：`run_evaluation.py --config <yaml> [--dry-run]` 声明并执行
  一次评估，链条为各层执行器 → aggregate_metrics（v3 + 诊断 + 自主级别）
  → report_html / report_index → tracking，产物落
  `evaluation/reports/<eval_name>/`。
- 配置是唯一事实源：层 / 格清单 / 臂 / 预算 / 超时全部在 yaml 配置声明，
  解析结果落 `reports/<eval_name>/eval_config_resolved.json`；配置
  fail-closed——缺 name / 非法 tool / 缺 fenixd_root 等非法配置退出码 1
  且 stderr 报「配置不可用」，不产出半截计划。
- dry-run 只出计划：`--dry-run` 打印「层 × 臂 × 格」计划并落
  eval_config_resolved.json，不执行任何层、不产生运行记录。
- 预算硬护栏：累计 cost_usd 超配置上限即停止后续格并标 skipped，报告含
  `budget_capped: true`；恰好等于上限不触发；缺 cost_usd 的记录按 0 计入
  并计 cost_unknown 计数，不猜测成本。
- 层失败隔离：任一层执行失败不阻断其他层，该层标 layer_error，整体退出码
  2 且 stderr 显式提示；报告链 fail-open 照常收口（跨批索引更新仍执行）；
  各层状态真值落 `eval_run_state.json`。
- 依赖缺席降级不造桩：依赖组件（如 l2_card_exec、tracking、autonomy
  派生）缺席时按层失败语义标 layer_error / skipped，不为缺席依赖自行
  造桩；autonomy_level / autonomy_distribution 未接通时在 metrics.json
  置 null 占位，报告缺口显「—」。
- 报告包契约：`reports/<eval_name>/` 含 metrics.json（schema_version 3.0，
  outcome_layer / product_layer / guardrails / diagnostics 四段）、
  report.html（Core 4 + 自主五卡、护栏条、臂对照、诊断区块）、
  eval_config_resolved.json 与 eval_run_state.json；跨批 index.html
  收录该批。
- tracking 幂等：运行记录写入 MLflow 本地运行库，按 record run_id tag
  去重，重复执行不重复写入。
- L3 记录隔离：扰动层记录落 `evaluation/faults/runs/`，不混入共享
  `evaluation/runs/` 聚合输入面。

## 关键行为

- 三层分派枚举：配置 `layers[].tool` 只允许 run_batch（L1）/ l2_card_exec
  （L2）/ run_fault_batch（L3）。
- 集成冒烟口径：2 格 L1 + 2 卡 L2 + 1 格 L3 × 2 臂（fenix / bare_agent），
  冒烟产物落 `evaluation/reports/eval_integration_smoke/`。

## 代码锚点

- 主实现：`evaluation/run_evaluation.py`；配置样例
  `evaluation/eval_config.yaml`
- 单源符号：`load_config` / `resolve_config`（配置解析与落盘）、
  `accumulate_cost` / `budget_check`（预算护栏）、`_DISPATCHERS`
  （三层分派表）、`_report_chain`（聚合与报告链）、`_track_records`
  （tracking 写入）、`write_state`（运行状态落盘）
- 消费方：L1 `evaluation/run_batch.py`、L2 `evaluation/l2_card_exec.py`、
  L3 `evaluation/faults/run_fault_batch.py`；聚合与报告复用
  `evaluation/aggregate_metrics.py`、`evaluation/report_html.py`、
  `evaluation/report_index.py`；运行库写入复用 `evaluation/tracking.py`
- 守卫测试：`tests/test_run_evaluation.py`

## 溯源

- 2026-12-31 add-evaluation-integration-runner（spec/changes/add-evaluation-integration-runner/）：新建本页——单命令三层 × 两臂集成、配置唯一事实源与 fail-closed、预算硬护栏、层失败隔离、依赖缺席降级不造桩、报告包契约与 tracking 幂等
