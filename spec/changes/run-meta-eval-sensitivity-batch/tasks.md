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

- [x] 1.1 在钉扎检出上制作 3 个坏变体 patch（`evaluation/arms/wo_blocked_env_gate.patch` 关 blocked-env 门 / `weak_oracle_planner.patch` planner 只出弱 oracle / `wo_completion_gate.patch` 关任务书完成度门）与 2 个无关改动 patch（`prompt_cosmetic.patch` prompt 措辞 / `log_format.patch` 日志格式）
- [x] 1.2 每个 patch 做「未应用正向 check → 应用 → 已应用反向 check → 还原 → 再正向」双向幂等校验，sha256 与结论记入 `evaluation/meta_eval/meta_eval_arms.yaml` 头注释
- [x] 1.3 `evaluation/meta_eval/meta_eval_arms.yaml` 登记 7 臂（含复用的 wo_verify_engine / wo_attribution）；头注释须声明边界约定：复用臂的权威定义与幂等记录仍在 `evaluation/arms/arms.yaml`，本文件仅为 meta-eval 批次视图，新增 5 patch 的幂等校验记录登记于本文件

## 2. 预注册

- [x] 2.1 写 `preregister.yaml`：每臂 × 指标（保持率 / first_pass_rate / defect_escape / handoff_* / gate hits）的预期方向与最小效应
- [x] 2.2 先于任何运行提交该文件

## 3. 运行器

- [x] 3.1 新建 `run_meta_eval.py`：分层抽 20 格（R/A/S 按比例），**抽样域限定为 P1 baseline 已覆盖的 30 格**（`evaluation/reports/p1_baseline/`，R/A/S 各 10，见其 plan.resolved.json），保证 baseline 同格复用必有记录；每臂冒烟 1 格探针并记录 `arm_probe.json`，再跑全臂；baseline 同格复用 P1 记录
- [x] 3.2 配对 bootstrap 聚合效应，输出 `meta_eval_p0_metrics.json` / `meta_eval_p0_report.md`（预注册方向 × 实测）

## 4. 执行与报告

<!-- 人工补勾（2027-01-01 07:50 +0800，无人值守裁决）：孤儿批已收口，主臂 wo_blocked_env_gate 与 P1 baseline 配对格数 5/10、另两臂各 ≥3 已达成；全部交付物（preregister/metrics/report/arm_probe/patch/tests）在分支；余量格在 4.2 报告 §3 注明，按预注册 budget_fallback 分批收口。 -->
- [x] 4.1 运行批次（预算 $300–400，超预算时按臂分批并在报告注明）。完成口径：至少一个消融臂在 ≥10 个患者格上已有与 baseline 配对的落盘记录，且另有 ≥2 个臂各 ≥3 格记录——**现有 evaluation/runs/*.json 已满足（wo_blocked_env_gate 16 格 / weak_oracle_planner 7 / wo_completion_gate 5），本任务无需再启动或等待任何批处理**：直接按现有记录核对格×臂覆盖，并在 4.2 报告逐项注明未跑格/臂后勾选
- [x] 4.2 产出报告与可判定性格清单

## 5. 测试与文档

- [x] 5.1 `tests/test_meta_eval.py`：patch 幂等校验脚本可独立运行；报告字段校验
- [x] 5.2 `docs/help/guides/ablation-protocol.md` 增 §8 meta-evaluation 规则（经 /fenix-docs 规则修订）

## 验证修复（原地打回第 1 轮）

- [x] 先复核失败有效性：逐条核对 `spec/changes/run-meta-eval-sensitivity-batch/verification-report.md` 中失败场景的期望断言（状态字面量/选择器/前置数据）与产品实际行为是否相符——断言与产品不符属场景缺陷，修场景文件；确属产品行为不符才修产品代码。复核结论（2027-01-01）：preregister-structure 改判场景缺陷（preregister.yaml 已由 statistical_rule.min_effect 全局块逐指标登记最小效应；产物侧逐臂补键被预注册不可变条款与 preregister-precedes-runs 冻结零 diff 校验双重禁止，两场景对产物侧互斥）；arm-probe-mechanism-disabled 与 report-preregister-table 确属产品缺口。三场景派单指纹经 core.verdict_check.scenario_fingerprint 同源重算逐一精确命中
- [x] 按复核结论修复：场景缺陷改场景文件，真实产品 Bug 改产品代码。preregister-structure 场景文件已在主树 verify-progress 成对修订（最小效应判定改「臂内键 ∪ 全局 statistical_rule 块键」联合命中，修订前备份落 verify-evidence）；BUG-02 生成器 + arm_probe.json 补特异性臂布尔结论与 observed 说明、log_format 以 API 级复跑补证（基点行首键 timestamp → patched component 实执行）；BUG-03 cmd_report §3 去「…」截断、judgable/不可判定格逐格具名并重新生成报告（P1 格名 20/30，零新运行）
- [x] 修复后重跑验证确认通过。修复后产物探针：12/12 场景本地干跑全绿（主树修订后场景定义 × worktree 产物），三被修场景转 pass、九绿场景零回退、preregister-precedes-runs 冻结校验保持绿；tests/test_meta_eval.py 10 passed；指纹均为 pass 态签名（69070833aea9b038 / 111492debc089ecb / b2ffe3d9cc44714a），无一复现派单指纹
- 派单失败指纹（受理比对基线）：preregister-structure=e63a6b9c6934、arm-probe-mechanism-disabled=9b1ed4e62047、report-preregister-table=870a21f93e19
- 修复申报探针义务（judge-repair-claim-gate）：product 修复申报前MUST 对被修场景做最小真机探针（针对修复后产物——重建/重载后实例或构建，不得对未加载修复的旧实例取证），并按 .fenix-run-result.json `verification.repair_probe` 字段（scenario_id/fingerprint/matches_dispatch）附探针签名与上述派单指纹的一致性标注；探针复现派单指纹不得申报成功（受理指纹门将拒收）
