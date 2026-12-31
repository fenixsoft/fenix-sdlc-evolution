# Tasks: add-evaluation-integration-runner — 评测集集成运行器

## Deliverables

```yaml
- path: evaluation/run_evaluation.py
  kind: new
- path: evaluation/eval_config.yaml
  kind: new
- path: evaluation/reports/eval_integration_smoke/eval_config_resolved.json
  kind: new
- path: evaluation/reports/eval_integration_smoke/metrics.json
  kind: new
- path: evaluation/reports/eval_integration_smoke/report.html
  kind: new
- path: evaluation/reports/index.html
  kind: modify
- path: tests/test_run_evaluation.py
  kind: new
- path: evaluation/README.md
  kind: modify
- path: docs/help/guides/ablation-protocol.md
  kind: modify
```

## 1. 运行器

- [x] 1.1 新建 `evaluation/run_evaluation.py`：解析 `evaluation/eval_config.yaml` → 计划（层 × 臂 × 格）→ 依次调用 run_batch（L1，bare_agent 臂走其既有 external 臂分派）/ l2_card_exec（L2）/ run_fault_batch（L3）→ aggregate_metrics → report_html + report_index → tracking；l2_card_exec / tracking 未交付时按 design D4 降级标注不造桩；`--dry-run` 只打印计划
- [x] 1.2 预算护栏：按运行记录 cost_usd 累计（记录缺 cost_usd 字段时按 0 计入并标 cost_unknown——实测 L1 部分历史记录与 L3 记录无该字段），超 cap 跳过后续格并标注 budget_capped；层失败标 layer_error 不阻断

## 2. 配置与冒烟

- [x] 2.1 写 `evaluation/eval_config.yaml`（冒烟：L1 2 格 / L2 2 卡 / L3 1 格 × baseline + bare_agent，cap 合理）
- [x] 2.2 运行冒烟，产出 `evaluation/reports/eval_integration_smoke/` 下 `eval_config_resolved.json`、`metrics.json`、`report.html`（报告包统一命名；原声明 `eval_integration_smoke_metrics.json`/`eval_integration_smoke_report.html` 系笔误，admin 裁决 deliverable-dispute 成立后修正并落 relocation 凭据）

## 3. 测试与文档

- [x] 3.1 `tests/test_run_evaluation.py`：dry-run / 预算护栏（mock 记录）/ 报告区块
- [x] 3.2 README 模块表与协议「一次评估的运行」小节；`docs/help/guides/ablation-protocol.md` 修订经 /fenix-docs 写作入口执行
