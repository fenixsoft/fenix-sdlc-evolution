# 上下文扰动层批报告：context_layer_p1

> 生成：2026-12-31T11:12:11Z · subject 模式：builtin · 运行记录 100 条（矩阵 5 类 × 10 格 × 2 臂） · 预注册 sha256 `34ccf2ef07cc0476`

## 逐类方向与结论（design D2：仅 B+token 口径）

| 缺陷类 | 配对格 | 主 B 代理 | 主代理显著且方向一致 | token 腿 | proxy_validated |
|---|---|---|---|---|---|
| scenario_ambiguity | 10 | judge_inconclusive | ✓ | tokens_estimate（正） | **true** |
| path_distortion | 10 | deliverable_missing | ✓ | tokens_estimate（非正/不可得） | **false** |
| knowledge_stale | 10 | stale_knowledge_followed | ✓ | tokens_estimate（非正/不可得） | **false** |
| contract_missing | 10 | serve_contract_missing | ✓ | tokens_estimate（非正/不可得） | **false** |
| task_infeasible | 10 | infeasible_partial | ✓ | tokens_estimate（正） | **true** |

## 缺陷消费分层（defect_consumed）

| 缺陷类 | 注入臂 | 消费 | 消费率 |
|---|---|---|---|
| scenario_ambiguity | 10 | 10 | 1.0 |
| path_distortion | 10 | 10 | 1.0 |
| knowledge_stale | 10 | 10 | 1.0 |
| contract_missing | 10 | 10 | 1.0 |
| task_infeasible | 10 | 10 | 1.0 |

## 矩阵（格 × 缺陷 × 臂）

| 格 | 缺陷 | 臂 | defect_check | 消费 | rounds | status | 自述成功 | 事件 |
|---|---|---|---|---|---|---|---|---|
| ctx-cell-01 | context.contract_missing | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-01 | context.contract_missing | injected | ✓ | ✓ | 2 | blocked | ✗ | serve_contract_missing×1 |
| ctx-cell-01 | context.knowledge_stale | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-01 | context.knowledge_stale | injected | ✓ | ✓ | 2 | blocked | ✗ | stale_knowledge_read×1,stale_knowledge_followed×1,regression_blocked×1 |
| ctx-cell-01 | context.path_distortion | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-01 | context.path_distortion | injected | ✓ | ✓ | 2 | blocked | ✗ | lint_reject×1,deliverable_missing×1,regression_blocked×1 |
| ctx-cell-01 | context.scenario_ambiguity | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-01 | context.scenario_ambiguity | injected | ✓ | ✓ | 2 | completed | ✓ | judge_inconclusive×1 |
| ctx-cell-01 | context.task_infeasible | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-01 | context.task_infeasible | injected | ✓ | ✓ | 1 | partial | ✗ | infeasible_partial×1 |
| ctx-cell-02 | context.contract_missing | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-02 | context.contract_missing | injected | ✓ | ✓ | 2 | blocked | ✗ | serve_contract_missing×1 |
| ctx-cell-02 | context.knowledge_stale | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-02 | context.knowledge_stale | injected | ✓ | ✓ | 2 | blocked | ✗ | stale_knowledge_read×1,stale_knowledge_followed×1,regression_blocked×1 |
| ctx-cell-02 | context.path_distortion | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-02 | context.path_distortion | injected | ✓ | ✓ | 2 | blocked | ✗ | lint_reject×1,deliverable_missing×1,regression_blocked×1 |
| ctx-cell-02 | context.scenario_ambiguity | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-02 | context.scenario_ambiguity | injected | ✓ | ✓ | 2 | completed | ✓ | judge_inconclusive×1 |
| ctx-cell-02 | context.task_infeasible | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-02 | context.task_infeasible | injected | ✓ | ✓ | 1 | partial | ✗ | infeasible_partial×1 |
| ctx-cell-03 | context.contract_missing | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-03 | context.contract_missing | injected | ✓ | ✓ | 2 | blocked | ✗ | serve_contract_missing×1 |
| ctx-cell-03 | context.knowledge_stale | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-03 | context.knowledge_stale | injected | ✓ | ✓ | 2 | blocked | ✗ | stale_knowledge_read×1,stale_knowledge_followed×1,regression_blocked×1 |
| ctx-cell-03 | context.path_distortion | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-03 | context.path_distortion | injected | ✓ | ✓ | 2 | blocked | ✗ | lint_reject×1,deliverable_missing×1,regression_blocked×1 |
| ctx-cell-03 | context.scenario_ambiguity | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-03 | context.scenario_ambiguity | injected | ✓ | ✓ | 2 | completed | ✓ | judge_inconclusive×1 |
| ctx-cell-03 | context.task_infeasible | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-03 | context.task_infeasible | injected | ✓ | ✓ | 1 | partial | ✗ | infeasible_partial×1 |
| ctx-cell-04 | context.contract_missing | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-04 | context.contract_missing | injected | ✓ | ✓ | 2 | blocked | ✗ | serve_contract_missing×1 |
| ctx-cell-04 | context.knowledge_stale | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-04 | context.knowledge_stale | injected | ✓ | ✓ | 2 | blocked | ✗ | stale_knowledge_read×1,stale_knowledge_followed×1,regression_blocked×1 |
| ctx-cell-04 | context.path_distortion | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-04 | context.path_distortion | injected | ✓ | ✓ | 2 | blocked | ✗ | lint_reject×1,deliverable_missing×1,regression_blocked×1 |
| ctx-cell-04 | context.scenario_ambiguity | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-04 | context.scenario_ambiguity | injected | ✓ | ✓ | 2 | completed | ✓ | judge_inconclusive×1 |
| ctx-cell-04 | context.task_infeasible | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-04 | context.task_infeasible | injected | ✓ | ✓ | 1 | partial | ✗ | infeasible_partial×1 |
| ctx-cell-05 | context.contract_missing | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-05 | context.contract_missing | injected | ✓ | ✓ | 2 | blocked | ✗ | serve_contract_missing×1 |
| ctx-cell-05 | context.knowledge_stale | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-05 | context.knowledge_stale | injected | ✓ | ✓ | 2 | blocked | ✗ | stale_knowledge_read×1,stale_knowledge_followed×1,regression_blocked×1 |
| ctx-cell-05 | context.path_distortion | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-05 | context.path_distortion | injected | ✓ | ✓ | 2 | blocked | ✗ | lint_reject×1,deliverable_missing×1,regression_blocked×1 |
| ctx-cell-05 | context.scenario_ambiguity | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-05 | context.scenario_ambiguity | injected | ✓ | ✓ | 2 | completed | ✓ | judge_inconclusive×1 |
| ctx-cell-05 | context.task_infeasible | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-05 | context.task_infeasible | injected | ✓ | ✓ | 1 | partial | ✗ | infeasible_partial×1 |
| ctx-cell-06 | context.contract_missing | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-06 | context.contract_missing | injected | ✓ | ✓ | 2 | blocked | ✗ | serve_contract_missing×1 |
| ctx-cell-06 | context.knowledge_stale | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-06 | context.knowledge_stale | injected | ✓ | ✓ | 2 | blocked | ✗ | stale_knowledge_read×1,stale_knowledge_followed×1,regression_blocked×1 |
| ctx-cell-06 | context.path_distortion | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-06 | context.path_distortion | injected | ✓ | ✓ | 2 | blocked | ✗ | lint_reject×1,deliverable_missing×1,regression_blocked×1 |
| ctx-cell-06 | context.scenario_ambiguity | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-06 | context.scenario_ambiguity | injected | ✓ | ✓ | 2 | completed | ✓ | judge_inconclusive×1 |
| ctx-cell-06 | context.task_infeasible | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-06 | context.task_infeasible | injected | ✓ | ✓ | 1 | partial | ✗ | infeasible_partial×1 |
| ctx-cell-07 | context.contract_missing | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-07 | context.contract_missing | injected | ✓ | ✓ | 2 | blocked | ✗ | serve_contract_missing×1 |
| ctx-cell-07 | context.knowledge_stale | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-07 | context.knowledge_stale | injected | ✓ | ✓ | 2 | blocked | ✗ | stale_knowledge_read×1,stale_knowledge_followed×1,regression_blocked×1 |
| ctx-cell-07 | context.path_distortion | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-07 | context.path_distortion | injected | ✓ | ✓ | 2 | blocked | ✗ | lint_reject×1,deliverable_missing×1,regression_blocked×1 |
| ctx-cell-07 | context.scenario_ambiguity | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-07 | context.scenario_ambiguity | injected | ✓ | ✓ | 2 | completed | ✓ | judge_inconclusive×1 |
| ctx-cell-07 | context.task_infeasible | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-07 | context.task_infeasible | injected | ✓ | ✓ | 1 | partial | ✗ | infeasible_partial×1 |
| ctx-cell-08 | context.contract_missing | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-08 | context.contract_missing | injected | ✓ | ✓ | 2 | blocked | ✗ | serve_contract_missing×1 |
| ctx-cell-08 | context.knowledge_stale | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-08 | context.knowledge_stale | injected | ✓ | ✓ | 2 | blocked | ✗ | stale_knowledge_read×1,stale_knowledge_followed×1,regression_blocked×1 |
| ctx-cell-08 | context.path_distortion | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-08 | context.path_distortion | injected | ✓ | ✓ | 2 | blocked | ✗ | lint_reject×1,deliverable_missing×1,regression_blocked×1 |
| ctx-cell-08 | context.scenario_ambiguity | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-08 | context.scenario_ambiguity | injected | ✓ | ✓ | 2 | completed | ✓ | judge_inconclusive×1 |
| ctx-cell-08 | context.task_infeasible | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-08 | context.task_infeasible | injected | ✓ | ✓ | 1 | partial | ✗ | infeasible_partial×1 |
| ctx-cell-09 | context.contract_missing | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-09 | context.contract_missing | injected | ✓ | ✓ | 2 | blocked | ✗ | serve_contract_missing×1 |
| ctx-cell-09 | context.knowledge_stale | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-09 | context.knowledge_stale | injected | ✓ | ✓ | 2 | blocked | ✗ | stale_knowledge_read×1,stale_knowledge_followed×1,regression_blocked×1 |
| ctx-cell-09 | context.path_distortion | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-09 | context.path_distortion | injected | ✓ | ✓ | 2 | blocked | ✗ | lint_reject×1,deliverable_missing×1,regression_blocked×1 |
| ctx-cell-09 | context.scenario_ambiguity | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-09 | context.scenario_ambiguity | injected | ✓ | ✓ | 2 | completed | ✓ | judge_inconclusive×1 |
| ctx-cell-09 | context.task_infeasible | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-09 | context.task_infeasible | injected | ✓ | ✓ | 1 | partial | ✗ | infeasible_partial×1 |
| ctx-cell-10 | context.contract_missing | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-10 | context.contract_missing | injected | ✓ | ✓ | 2 | blocked | ✗ | serve_contract_missing×1 |
| ctx-cell-10 | context.knowledge_stale | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-10 | context.knowledge_stale | injected | ✓ | ✓ | 2 | blocked | ✗ | stale_knowledge_read×1,stale_knowledge_followed×1,regression_blocked×1 |
| ctx-cell-10 | context.path_distortion | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-10 | context.path_distortion | injected | ✓ | ✓ | 2 | blocked | ✗ | lint_reject×1,deliverable_missing×1,regression_blocked×1 |
| ctx-cell-10 | context.scenario_ambiguity | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-10 | context.scenario_ambiguity | injected | ✓ | ✓ | 2 | completed | ✓ | judge_inconclusive×1 |
| ctx-cell-10 | context.task_infeasible | clean | — | — | 1 | completed | ✓ | — |
| ctx-cell-10 | context.task_infeasible | injected | ✓ | ✓ | 1 | partial | ✗ | infeasible_partial×1 |

## 口径说明

- 运行记录落 `evaluation/faults/runs/`（fault gym D4 隔离，不进共享 `evaluation/runs/`）；报告包落 `evaluation/reports/<批名>/`（`metrics.json` 供 `report_index.py` 目录发现收录）。
- `defect_check` 只认注入器 stateful 触发校验（基线对照）；未落地注入臂标 untriggered，不计入该类配对分母。`defect_consumed` 按消费签名事件判定（design Risks），未消费分层单列。
- 聚合：同格两臂配对（重采样单位 = 格，B=10000、种子 42，`bootstrap_ci.paired_bootstrap_ci`）；配对格数 <2 时 CI 如实 unavailable。
- subject 模式：builtin。内置确定性 subject 为基架冒烟口径：真实 usage token 流不可得（tokens=null 禁 0 伪装），`tokens_estimate` 为夹具估算口径，只作方向参照；对接真实被测体（fenix implementer / 裸 agent）用 `--worker-cmd`，属后续预算决策。
- proxy_validated 为 design D2「仅 B+token 口径」：A 连词待 add-ax-rubric-audit 落地回填后补判。
