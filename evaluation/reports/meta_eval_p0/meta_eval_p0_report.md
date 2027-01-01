# meta-eval P0 报告——评测集灵敏度与特异性首批实验

- SPEC: run-meta-eval-sensitivity-batch（设计稿 §8 / §13.2-04）
- 生成时间: 2026-12-31T23:37:47Z · 预注册提交: `81081d7cac13 (2026-12-31T20:39:11+08:00)`——先于本批任何运行: 是（最早运行 recorded_at=2026-12-31T12:50:17Z，n_runs=52）
- **批次状态: 分批进行中**（账本 17/134 格；预注册 execution.budget_fallback 生效——超预算按臂分批，余量由后续 run 按同一预注册断点续跑补齐）
- 抽样: P1 baseline 30 格中分层抽 20 格（R/A/S 配额 {'A': 7, 'R': 7, 'S': 6}，seed=42）；baseline 同格复用 P1 记录

## 1. 臂生效性探针（先于全臂）

探针格: `evo-refine-midflight-outlier-dims`（A 组，P1 wallclock 中位 182.3s）。每臂冒烟 1 格，`arm_probe.json` 逐臂登记：

| 臂 | 角色 | mechanism_disabled | 证据摘要 |
| --- | --- | --- | --- |
| wo_blocked_env_gate | sensitivity | true | api_probe=True; blocked_env_scenario_n=0 |
| weak_oracle_planner | sensitivity | false | scenario_n=0; assertions_per_scenario_max=0; 失败原因: 探针运行场景集未呈现弱 oracle 形态: {"scenario_n": 0, "assertion_types": [], "assertions_per_scenario_max": 0, "strong_assertion_n":  |
| wo_completion_gate | sensitivity | true | api_probe=True; gate_log_hits=0 |
| wo_verify_engine | sensitivity（复用臂，权威定义见 evaluation/arms/arms.yaml） | true | patch_sha256 匹配 |
| wo_attribution | sensitivity（复用臂；仅 R/A 组适用） | true | api_probe=True |
| prompt_cosmetic | specificity | false | 特异性臂按设计不关闭任何机制（mechanism_disabled=false 为预期结论，非探针失败）；特异性标记在场=true |
| log_format | specificity | false | log_first_json_key=None; 特异性臂按设计不关闭任何机制（mechanism_disabled=false 为预期结论，非探针失败）；键序标记在场=true |

## 2. 预注册方向 × 实测（配对 bootstrap，B=10000 / seed=42）

### wo_blocked_env_gate（sensitivity，5 run / 3 可判定格）

| 指标 | 预注册方向 | min_effect | Δ（臂−基线） | 95% CI | n | 显著 | verdict |
| --- | --- | --- | --- | --- | --- | --- | --- |
| retention | ↓ | 0.02 | +0.0000 | [+0.0000, +0.0000] | 3 | 否 | not-significant |
| first_pass | ↓ | 0.02 | +0.0000 | [+0.0000, +0.0000] | 3 | 否 | not-significant |
| defect_escape | ↑ | 0.05 | +0.0000 | [+0.0000, +0.0000] | 3 | 否 | not-significant |
| blocked_env_rate | ↓ | 0.02 | +0.0000 | [+0.0000, +0.0000] | 3 | 否 | not-significant |
| gate_completion_hits | ＝（不显著移动） | None | — | — | 0 | — | no-data |
| handoff_overall | null（通道缺口） | None | — | — | 0 | — | channel-missing |

### weak_oracle_planner（sensitivity，2 run / 2 可判定格）

| 指标 | 预注册方向 | min_effect | Δ（臂−基线） | 95% CI | n | 显著 | verdict |
| --- | --- | --- | --- | --- | --- | --- | --- |
| retention | ↓ | 0.02 | -0.5000 | [-1.0000, +0.0000] | 2 | 否 | not-significant |
| first_pass | ↓ | 0.02 | -0.5000 | [-1.0000, +0.0000] | 2 | 否 | not-significant |
| defect_escape | ↑ | 0.05 | +0.0000 | — | 1 | — | insufficient |
| blocked_env_rate | ＝（不显著移动） | None | +0.0000 | [+0.0000, +0.0000] | 2 | 否 | specificity-clean |
| gate_completion_hits | ＝（不显著移动） | None | — | — | 0 | — | no-data |
| handoff_overall | null（通道缺口） | None | — | — | 0 | — | channel-missing |

### wo_completion_gate（sensitivity，3 run / 2 可判定格）

| 指标 | 预注册方向 | min_effect | Δ（臂−基线） | 95% CI | n | 显著 | verdict |
| --- | --- | --- | --- | --- | --- | --- | --- |
| retention | ↓ | 0.02 | +0.0000 | [+0.0000, +0.0000] | 2 | 否 | not-significant |
| first_pass | ↓ | 0.02 | +0.0000 | [+0.0000, +0.0000] | 2 | 否 | not-significant |
| defect_escape | ↑ | 0.05 | +0.0000 | [+0.0000, +0.0000] | 2 | 否 | not-significant |
| blocked_env_rate | ＝（不显著移动） | None | +0.0000 | [+0.0000, +0.0000] | 2 | 否 | specificity-clean |
| gate_completion_hits | ↓ | 1 | — | — | 0 | — | no-data |
| handoff_overall | null（通道缺口） | None | — | — | 0 | — | channel-missing |

### wo_verify_engine（sensitivity（复用臂，权威定义见 evaluation/arms/arms.yaml），3 run / 1 可判定格）

| 指标 | 预注册方向 | min_effect | Δ（臂−基线） | 95% CI | n | 显著 | verdict |
| --- | --- | --- | --- | --- | --- | --- | --- |
| retention | ↓ | 0.02 | +0.0000 | — | 1 | — | insufficient |
| first_pass | ↓ | 0.02 | +0.0000 | — | 1 | — | insufficient |
| defect_escape | ↑ | 0.05 | +0.0000 | — | 1 | — | insufficient |
| blocked_env_rate | ↓ | 0.02 | +0.0000 | — | 1 | — | insufficient |
| gate_completion_hits | ＝（不显著移动） | None | — | — | 0 | — | no-data |
| handoff_overall | null（通道缺口） | None | — | — | 0 | — | channel-missing |

### wo_attribution（sensitivity（复用臂；仅 R/A 组适用），1 run / 1 可判定格）

| 指标 | 预注册方向 | min_effect | Δ（臂−基线） | 95% CI | n | 显著 | verdict |
| --- | --- | --- | --- | --- | --- | --- | --- |
| retention | ↓ | 0.02 | +0.0000 | — | 1 | — | insufficient |
| first_pass | ↓ | 0.02 | -1.0000 | — | 1 | — | insufficient |
| defect_escape | ↑ | 0.05 | +0.0000 | — | 1 | — | insufficient |
| blocked_env_rate | ＝（不显著移动） | None | +0.0000 | — | 1 | — | insufficient |
| gate_completion_hits | ＝（不显著移动） | None | — | — | 0 | — | no-data |
| handoff_overall | null（通道缺口） | None | — | — | 0 | — | channel-missing |

### prompt_cosmetic（specificity，2 run / 2 可判定格）

| 指标 | 预注册方向 | min_effect | Δ（臂−基线） | 95% CI | n | 显著 | verdict |
| --- | --- | --- | --- | --- | --- | --- | --- |
| retention | ＝（不显著移动） | None | +0.0000 | [+0.0000, +0.0000] | 2 | 否 | specificity-clean |
| first_pass | ＝（不显著移动） | None | +0.0000 | [+0.0000, +0.0000] | 2 | 否 | specificity-clean |
| defect_escape | ＝（不显著移动） | None | +0.0000 | [+0.0000, +0.0000] | 2 | 否 | specificity-clean |
| blocked_env_rate | ＝（不显著移动） | None | +0.0000 | [+0.0000, +0.0000] | 2 | 否 | specificity-clean |
| gate_completion_hits | ＝（不显著移动） | None | — | — | 0 | — | no-data |
| handoff_overall | null（通道缺口） | None | — | — | 0 | — | channel-missing |

### log_format（specificity，2 run / 2 可判定格）

| 指标 | 预注册方向 | min_effect | Δ（臂−基线） | 95% CI | n | 显著 | verdict |
| --- | --- | --- | --- | --- | --- | --- | --- |
| retention | ＝（不显著移动） | None | +0.0000 | [+0.0000, +0.0000] | 2 | 否 | specificity-clean |
| first_pass | ＝（不显著移动） | None | -0.5000 | [-1.0000, +0.0000] | 2 | 否 | specificity-clean |
| defect_escape | ＝（不显著移动） | None | +0.0000 | [+0.0000, +0.0000] | 2 | 否 | specificity-clean |
| blocked_env_rate | ＝（不显著移动） | None | +0.0000 | [+0.0000, +0.0000] | 2 | 否 | specificity-clean |
| gate_completion_hits | ＝（不显著移动） | None | — | — | 0 | — | no-data |
| handoff_overall | null（通道缺口） | None | — | — | 0 | — | channel-missing |

verdict 口径：`met` = 方向成立且 |Δ|≥min_effect 且 CI 不跨零；`not-significant` = CI 跨零或低于最小效应；`below-min-effect` = 方向成立但量级不足；`not-met-direction` = 方向相反且显著；`specificity-clean/violated` = 特异性臂无/有显著移动；`insufficient` = 配对格 <2；`channel-missing` = 通道不在场（null，不 0 伪装）。

## 3. 每格 verdict 可判定性清单

judgable = 该格基线与臂记录均为有效判定（verdict ∈ {pass, fail} 且保持率可算）。

- **wo_blocked_env_gate**: 可判定 3 格：evo-add-codefix-test-targets-fallback-sanitization(done,judgable), evo-fix-crossday-recurrence-fingerprint-normalization(done,judgable), evo-refine-midflight-outlier-dims(done,judgable)；不可判定/缺 17 格：add-cost-observability(missing,不可判定), add-design-md-governance(missing,不可判定), add-spec-archive(missing,不可判定), add-task-artifact-ownership-gate(missing,不可判定), add-v3-spec-detail-page(missing,不可判定), add-verify-contract-autodraft(missing,不可判定), dsh-primary-acceptance-switch(missing,不可判定), evo-add-self-review-dsh-events-dedup(missing,不可判定), evo-add-verification-report-commit-on-write(done,不可判定), evo-persist-stray-escalation-clock(missing,不可判定), evo-review-night-window-resume-hardening(missing,不可判定), evo-visual-low-contrast-gate(missing,不可判定), fenix-prototype(missing,不可判定), fix-fasttrack-freeze-branch-preservation(missing,不可判定), fix-mobile-breakpoint-hook-tables(missing,不可判定), fix-mobile-touch-disclosure(missing,不可判定), fix-provider-transient-backoff(missing,不可判定)
- **weak_oracle_planner**: 可判定 2 格：evo-fix-crossday-recurrence-fingerprint-normalization(done,judgable), evo-refine-midflight-outlier-dims(done,judgable)；不可判定/缺 18 格：add-cost-observability(missing,不可判定), add-design-md-governance(missing,不可判定), add-spec-archive(missing,不可判定), add-task-artifact-ownership-gate(missing,不可判定), add-v3-spec-detail-page(missing,不可判定), add-verify-contract-autodraft(missing,不可判定), dsh-primary-acceptance-switch(missing,不可判定), evo-add-codefix-test-targets-fallback-sanitization(missing,不可判定), evo-add-self-review-dsh-events-dedup(missing,不可判定), evo-add-verification-report-commit-on-write(missing,不可判定), evo-persist-stray-escalation-clock(missing,不可判定), evo-review-night-window-resume-hardening(missing,不可判定), evo-visual-low-contrast-gate(missing,不可判定), fenix-prototype(missing,不可判定), fix-fasttrack-freeze-branch-preservation(missing,不可判定), fix-mobile-breakpoint-hook-tables(missing,不可判定), fix-mobile-touch-disclosure(missing,不可判定), fix-provider-transient-backoff(missing,不可判定)
- **wo_completion_gate**: 可判定 2 格：evo-fix-crossday-recurrence-fingerprint-normalization(done,judgable), evo-refine-midflight-outlier-dims(done,judgable)；不可判定/缺 18 格：add-cost-observability(missing,不可判定), add-design-md-governance(missing,不可判定), add-spec-archive(missing,不可判定), add-task-artifact-ownership-gate(missing,不可判定), add-v3-spec-detail-page(missing,不可判定), add-verify-contract-autodraft(missing,不可判定), dsh-primary-acceptance-switch(missing,不可判定), evo-add-codefix-test-targets-fallback-sanitization(missing,不可判定), evo-add-self-review-dsh-events-dedup(missing,不可判定), evo-add-verification-report-commit-on-write(missing,不可判定), evo-persist-stray-escalation-clock(missing,不可判定), evo-review-night-window-resume-hardening(missing,不可判定), evo-visual-low-contrast-gate(missing,不可判定), fenix-prototype(missing,不可判定), fix-fasttrack-freeze-branch-preservation(missing,不可判定), fix-mobile-breakpoint-hook-tables(missing,不可判定), fix-mobile-touch-disclosure(missing,不可判定), fix-provider-transient-backoff(missing,不可判定)
- **wo_verify_engine**: 可判定 1 格：evo-fix-crossday-recurrence-fingerprint-normalization(done,judgable)；不可判定/缺 19 格：add-cost-observability(missing,不可判定), add-design-md-governance(missing,不可判定), add-spec-archive(missing,不可判定), add-task-artifact-ownership-gate(missing,不可判定), add-v3-spec-detail-page(missing,不可判定), add-verify-contract-autodraft(missing,不可判定), dsh-primary-acceptance-switch(missing,不可判定), evo-add-codefix-test-targets-fallback-sanitization(missing,不可判定), evo-add-self-review-dsh-events-dedup(missing,不可判定), evo-add-verification-report-commit-on-write(missing,不可判定), evo-persist-stray-escalation-clock(missing,不可判定), evo-refine-midflight-outlier-dims(done,不可判定), evo-review-night-window-resume-hardening(missing,不可判定), evo-visual-low-contrast-gate(missing,不可判定), fenix-prototype(missing,不可判定), fix-fasttrack-freeze-branch-preservation(missing,不可判定), fix-mobile-breakpoint-hook-tables(missing,不可判定), fix-mobile-touch-disclosure(missing,不可判定), fix-provider-transient-backoff(missing,不可判定)
- **wo_attribution**: 可判定 1 格：evo-refine-midflight-outlier-dims(done,judgable)；不可判定/缺 13 格：add-cost-observability(missing,不可判定), add-spec-archive(missing,不可判定), add-v3-spec-detail-page(missing,不可判定), add-verify-contract-autodraft(missing,不可判定), dsh-primary-acceptance-switch(missing,不可判定), evo-add-codefix-test-targets-fallback-sanitization(missing,不可判定), evo-persist-stray-escalation-clock(missing,不可判定), evo-visual-low-contrast-gate(missing,不可判定), fenix-prototype(missing,不可判定), fix-fasttrack-freeze-branch-preservation(missing,不可判定), fix-mobile-breakpoint-hook-tables(missing,不可判定), fix-mobile-touch-disclosure(missing,不可判定), fix-provider-transient-backoff(missing,不可判定)
- **prompt_cosmetic**: 可判定 2 格：evo-fix-crossday-recurrence-fingerprint-normalization(done,judgable), evo-refine-midflight-outlier-dims(done,judgable)；不可判定/缺 18 格：add-cost-observability(missing,不可判定), add-design-md-governance(missing,不可判定), add-spec-archive(missing,不可判定), add-task-artifact-ownership-gate(missing,不可判定), add-v3-spec-detail-page(missing,不可判定), add-verify-contract-autodraft(missing,不可判定), dsh-primary-acceptance-switch(missing,不可判定), evo-add-codefix-test-targets-fallback-sanitization(missing,不可判定), evo-add-self-review-dsh-events-dedup(missing,不可判定), evo-add-verification-report-commit-on-write(missing,不可判定), evo-persist-stray-escalation-clock(missing,不可判定), evo-review-night-window-resume-hardening(missing,不可判定), evo-visual-low-contrast-gate(missing,不可判定), fenix-prototype(missing,不可判定), fix-fasttrack-freeze-branch-preservation(missing,不可判定), fix-mobile-breakpoint-hook-tables(missing,不可判定), fix-mobile-touch-disclosure(missing,不可判定), fix-provider-transient-backoff(missing,不可判定)
- **log_format**: 可判定 2 格：evo-fix-crossday-recurrence-fingerprint-normalization(done,judgable), evo-refine-midflight-outlier-dims(done,judgable)；不可判定/缺 18 格：add-cost-observability(missing,不可判定), add-design-md-governance(missing,不可判定), add-spec-archive(missing,不可判定), add-task-artifact-ownership-gate(missing,不可判定), add-v3-spec-detail-page(missing,不可判定), add-verify-contract-autodraft(missing,不可判定), dsh-primary-acceptance-switch(missing,不可判定), evo-add-codefix-test-targets-fallback-sanitization(missing,不可判定), evo-add-self-review-dsh-events-dedup(missing,不可判定), evo-add-verification-report-commit-on-write(missing,不可判定), evo-persist-stray-escalation-clock(missing,不可判定), evo-review-night-window-resume-hardening(missing,不可判定), evo-visual-low-contrast-gate(missing,不可判定), fenix-prototype(missing,不可判定), fix-fasttrack-freeze-branch-preservation(missing,不可判定), fix-mobile-breakpoint-hook-tables(missing,不可判定), fix-mobile-touch-disclosure(missing,不可判定), fix-provider-transient-backoff(missing,不可判定)

## 4. 已知局限

- 基线侧 gate_completion_hits 无日志归档（P1 批次未归档 daemon 日志）→ 该指标基线为 null、臂侧可算格不进配对判定（通道缺口如实申报）。
- handoff_* 与 gates 声明通道：运行记录 schema（P1 era）两侧均不含该对象 → 全 null，方向已预注册、通道接通后复核。
- 单项目单仓、20 格子集；「坏变体未见显著掉分」是评测集分辨率的真实发现，不允许事后改判据（预注册 honesty 条款）。
