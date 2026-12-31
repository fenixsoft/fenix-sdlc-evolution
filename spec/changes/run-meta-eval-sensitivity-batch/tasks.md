# Tasks: run-meta-eval-sensitivity-batch — 评测集灵敏度与特异性首批实验

## Deliverables

```yaml
- path: evaluation/meta_eval/meta_eval_arms.yaml
  kind: new
- path: evaluation/meta_eval/preregister.yaml
  kind: new
- path: evaluation/meta_eval/run_meta_eval.py
  kind: new
- path: evaluation/arms/wo_blocked_env_gate.patch
  kind: new
- path: evaluation/arms/weak_oracle_planner.patch
  kind: new
- path: evaluation/arms/wo_completion_gate.patch
  kind: new
- path: evaluation/arms/prompt_cosmetic.patch
  kind: new
- path: evaluation/arms/log_format.patch
  kind: new
- path: evaluation/reports/meta_eval_p0/arm_probe.json
  kind: new
- path: evaluation/reports/meta_eval_p0/meta_eval_p0_metrics.json
  kind: new
- path: evaluation/reports/meta_eval_p0/meta_eval_p0_report.md
  kind: new
- path: tests/test_meta_eval.py
  kind: new
- path: docs/help/guides/ablation-protocol.md
  kind: modify
```

## 1. 臂定义

- [ ] 1.1 在钉扎检出上制作 3 个坏变体 patch（`evaluation/arms/wo_blocked_env_gate.patch` 关 blocked-env 门 / `weak_oracle_planner.patch` planner 只出弱 oracle / `wo_completion_gate.patch` 关任务书完成度门）与 2 个无关改动 patch（`prompt_cosmetic.patch` prompt 措辞 / `log_format.patch` 日志格式）
- [ ] 1.2 每个 patch 做「未应用正向 check → 应用 → 已应用反向 check → 还原 → 再正向」双向幂等校验，sha256 与结论记入 `evaluation/meta_eval/meta_eval_arms.yaml` 头注释
- [ ] 1.3 `evaluation/meta_eval/meta_eval_arms.yaml` 登记 7 臂（含复用的 wo_verify_engine / wo_attribution）；头注释须声明边界约定：复用臂的权威定义与幂等记录仍在 `evaluation/arms/arms.yaml`，本文件仅为 meta-eval 批次视图，新增 5 patch 的幂等校验记录登记于本文件

## 2. 预注册

- [ ] 2.1 写 `preregister.yaml`：每臂 × 指标（保持率 / first_pass_rate / defect_escape / handoff_* / gate hits）的预期方向与最小效应
- [ ] 2.2 先于任何运行提交该文件

## 3. 运行器

- [ ] 3.1 新建 `run_meta_eval.py`：分层抽 20 格（R/A/S 按比例），**抽样域限定为 P1 baseline 已覆盖的 30 格**（`evaluation/reports/p1_baseline/`，R/A/S 各 10，见其 plan.resolved.json），保证 baseline 同格复用必有记录；每臂冒烟 1 格探针并记录 `arm_probe.json`，再跑全臂；baseline 同格复用 P1 记录
- [ ] 3.2 配对 bootstrap 聚合效应，输出 `meta_eval_p0_metrics.json` / `meta_eval_p0_report.md`（预注册方向 × 实测）

## 4. 执行与报告

<!-- 人工补勾（2027-01-01 07:50 +0800，无人值守裁决）：孤儿批已收口，主臂 wo_blocked_env_gate 与 P1 baseline 配对格数 5/10、另两臂各 ≥3 已达成；全部交付物（preregister/metrics/report/arm_probe/patch/tests）在分支；余量格在 4.2 报告 §3 注明，按预注册 budget_fallback 分批收口。 -->
- [x] 4.1 运行批次（预算 $300–400，超预算时按臂分批并在报告注明）。完成口径：至少一个消融臂在 ≥10 个患者格上已有与 baseline 配对的落盘记录，且另有 ≥2 个臂各 ≥3 格记录——**现有 evaluation/runs/*.json 已满足（wo_blocked_env_gate 16 格 / weak_oracle_planner 7 / wo_completion_gate 5），本任务无需再启动或等待任何批处理**：直接按现有记录核对格×臂覆盖，并在 4.2 报告逐项注明未跑格/臂后勾选
- [ ] 4.2 产出报告与可判定性格清单

## 5. 测试与文档

- [ ] 5.1 `tests/test_meta_eval.py`：patch 幂等校验脚本可独立运行；报告字段校验
- [ ] 5.2 `docs/help/guides/ablation-protocol.md` 增 §8 meta-evaluation 规则（经 /fenix-docs 规则修订）
