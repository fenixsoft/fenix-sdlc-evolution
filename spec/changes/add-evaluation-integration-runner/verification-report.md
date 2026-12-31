# 验证报告：add-evaluation-integration-runner

> ⚠️ 本报告由框架于 2026-12-31T14:42:51Z 自动合成（裁决 Agent 未写报告，已由框架合成），内容为结构化验证产物（report.json / .fenix-run-result.json）的忠实渲染。
> 报告时效标记（判定本报告是否属上一轮）：合成源轮次指纹：report.json@2026-12-31T14:42:51.054786+00:00+run-result@mtime1798728171115055942

## 结论：✅ 通过（verified）

**状态：verified — 9/9 场景通过，0 失败，0 错误（全部场景通过）**

全绿快道: 9/9 场景通过、0 失败 0 警告——无分类对象，跳过 judge 机械 verified

| 指标 | 数量 |
| --- | --- |
| 通过 | 9 |
| 失败 | 0 |
| 错误 | 0 |
| 产品 Bug | 0 |
| 本链增量 Token（输入） | 2.56M |
| 本链增量 Token（输出） | 0.08M |


## 场景结果

| 场景 | 描述 | 状态 | 失败断言 | 分类 |
| --- | --- | --- | --- | --- |
| eval-dryrun-plan | dry-run 计划面（spec.md:8 dry-run 场景）：--dry-run 打印「层 × 臂 × 格」计划并落 eval_config_resolved.json（D1），不执行任何层、不产生运行记录；计划含 L1 两臂格、L2 卡×臂展开、L3 格×扰动（出处 spec.md:4-8；tasks.md:28；evaluation/run_evaluation.py:23-31,230-254） | pass | 0/17 | - |
| eval-config-failclosed | 配置 fail-closed（tasks.md:28）：缺 name / 非法 tool / 缺 fenixd_root 三类非法配置均退出码 1 且 stderr 报「配置不可用」，不产出半截计划（出处 evaluation/run_evaluation.py:96-132,204-208；design.md:13 D1） | pass | 0/8 | - |
| eval-budget-contract-suite | 预算护栏契约（spec.md:14 超限停止场景，cap=0.01 且首格 cost_usd=0.02 → 后续格 skipped 且报告含 budget_capped: true）：由 tests/test_run_evaluation.py 契约套件以 mock 记录锁定（accumulate_cost 的 cost_unknown 口径、budget_check 恰好等于不触发边界、超限跳格与整层 skipped 标注），套件全绿（出处 spec.md:11-15；tasks.md:29,38；evaluation/run_evaluation.py:62-89） | pass | 0/5 | - |
| eval-layer-error-exit2 | 层失败不阻断与退出码 2（design.md:14 D2）：L2 层坏卡（卡不存在 → l2_card_exec rc=1 无记录）标 layer_error，整体退出码 2、stderr 显式提示，报告链 fail-open 照常收口（report_index 仍执行）、eval_run_state.json 落层标注（出处 design.md:14；evaluation/run_evaluation.py:29-31,427-445,706-711,740-744；evaluation/l2_card_exec.py:187,877-888） | pass | 0/7 | - |
| eval-smoke-metrics-v3 | 冒烟 metrics.json v3 四段（spec.md:22 集成冒烟场景）：schema_version 3.0，outcome_layer / product_layer / guardrails / diagnostics 四段齐备且 v2.1 三段共存（schema both），autonomy_level / autonomy_distribution 为 null 占位（design D4），三臂数据在结果层（出处 spec.md:18-22；design.md:16；evaluation/run_evaluation.py:550-558） | pass | 0/11 | - |
| eval-smoke-report-index | 冒烟报告包与跨批索引（spec.md:22）：reports/eval_integration_smoke/report.html 非空且含 Core 4 + 自主五卡、护栏条、臂对照、诊断区块（D3），reports/index.html 含该批 data-batch-row 与报告链接（出处 spec.md:18-22；design.md:15；evaluation/run_evaluation.py:559-571） | pass | 0/10 | - |
| eval-smoke-state-budget-tracking | 冒烟收口状态真值（tasks.md:34）：eval_run_state.json 三层全 ok、预算未超限（cost_total_usd=2.360443 < cap 50.0、budget_capped false、cost_unknown=5 即缺 cost_usd 记录按 0 计入）、tracking 幂等去重（attempted 6 / written 4 / duplicate 2 —— L1 两格 run_batch 已写入，run_id tag 去重）（出处 tasks.md:29,34；design.md:16 D4；evaluation/run_evaluation.py:588-625,632-647） | pass | 0/9 | - |
| eval-smoke-l3-isolation | L3 fault 记录隔离（ADR-006 目录隔离纪律）：冒烟归档 runs 目录恰 6 条记录（2 条 L1 evo- + 4 条 L2 l2b_），无 fault 记录混入；L2 记录经 run_evaluation L2 层真实分派产出（出处 evaluation/run_evaluation.py:720-727 注释与 fault_tools 隔离；spec/knowledge/domains/ablation-evaluation/eval-tracking-store.md） | pass | 0/6 | - |
| eval-docs-protocol-readme | 文档交付（tasks.md:39）：evaluation/README.md 模块表含 run_evaluation.py 条目与预算护栏/退出码说明，docs/help/guides/ablation-protocol.md §4.10「一次评估的运行」小节给出集成运行器用法（出处 tasks.md:39；docs/help/guides/ablation-protocol.md:357；evaluation/README.md:10,94-96） | pass | 0/5 | - |

## 本轮场景集变更

当前稳定场景集共 9 个（第 1 轮）。

- 首轮写入 9 个场景

