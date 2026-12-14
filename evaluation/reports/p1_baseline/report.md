# P1 baseline 报告（Path 2 · baseline × 30 + 可重复性 6 格 × 3 · surgeon da737dd95）

> 生成 2026-12-15 04:04:39 · 运行记录 45 条 · surgeon_base_commit=da737dd95467acd9050eba13370f6ef78907d55e · pinned_checkout=/mnt/docker-nvme/root/fenixd-eval-pinned · parallel=4 · timeout= R:7200s / A · protocol=ablation-protocol.md v2.1

## 每格明细

| 组 | spec | arm | verdict | daemon 终态 | rounds | tok in | tok out | $ | 墙钟 s | 期望 pass | 回归(失败/缺失) | 保持率 | 消费/执行/冻结 | 停靠 | 推断 | rerun | load1 | 备注 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A | `add-fenix-dsh-bundle` | baseline | **fail** | testing | 0 | 6760876 | 45667 | 5.13 | 1023.2 | 20 | 20(20/0) | 0.0 | 0/0/20 | blocked |  |  | 8.90087890625 | 重放未产出验证报告（未达验证段） |
| A | `add-fenix-dsh-bundle` | baseline | **pass** | done | 0 | 1468248 | 14574 | 1.45 | 412.6 | 20 | 0(0/0) | 1.0 | 20/20/20 |  |  |  | 1.78271484375 |  |
| A | `add-fenix-dsh-bundle` | baseline | **pass** | done | 0 | 1912999 | 18631 | 1.83 | 472.7 | 20 | 0(0/0) | 1.0 | 20/20/20 |  |  |  | 4.3310546875 |  |
| A | `add-integration-test-env` | baseline | **fail** | implementing | 1 | — | — | — | 5408.1 | 10 | 10(10/0) | 0.0 | 0/0/10 |  |  |  |  | 重放未产出验证报告（未达验证段） |
| A | `add-integration-test-env` | baseline | **pass** | done | 1 | 921660 | 2453 | 12.88 | 2424.5 | 10 | 0(0/0) | 1.0 | 10/10/10 |  |  | ✓ | 4.7568359375 |  |
| A | `dsh-primary-acceptance-switch` | baseline | **pass** | done | 1 | 5088737 | 40973 | 4.18 | 672.9 | 12 | 0(0/0) | 1.0 | 12/12/12 |  |  |  | 3.12451171875 |  |
| A | `evo-add-codefix-test-targets-fallback-sanitization` | baseline | **pass** | done | 1 | 3572314 | 36814 | 3.21 | 272.4 | 12 | 0(0/0) | 1.0 | 12/12/12 |  |  |  | 2.16259765625 |  |
| A | `evo-code-review-vendored-scope` | baseline | **pass** | done | 1 | 1191440 | 14595 | 1.44 | 242.4 | 8 | 0(0/0) | 1.0 | 8/8/8 |  |  |  | 2.53564453125 |  |
| A | `evo-persist-stray-escalation-clock` | baseline | **fail** | implemented | 1 | 2159085 | 24718 | 2.26 | 5407.8 | 12 | 3(3/0) | 0.75 | 12/12/12 |  |  |  |  |  |
| A | `evo-persist-stray-escalation-clock` | baseline | **fail** | done | 1 | 1857410 | 47233 | 3.07 | 812.9 | 12 | 2(0/2) | 0.8333 | 10/10/12 |  |  | ✓ | 4.29052734375 |  |
| A | `evo-refine-midflight-outlier-dims` | baseline | **pass** | done | 1 | 1679958 | 11283 | 1.55 | 182.3 | 17 | 0(0/0) | 1.0 | 17/17/17 |  |  |  | 4.30908203125 |  |
| A | `evo-visual-low-contrast-gate` | baseline | **fail** | done | 1 | 5729275 | 54799 | 5.08 | 462.7 | 15 | 1(0/1) | 0.9333 | 14/14/15 |  |  |  | 2.30322265625 |  |
| A | `fenix-prototype` | baseline | **pass** | done | 1 | 1503888 | 19536 | 1.78 | 442.7 | 18 | 0(0/0) | 1.0 | 18/18/18 |  |  |  | 2.71630859375 |  |
| A | `fenix-prototype` | baseline | **pass** | done | 1 | 1891719 | 15675 | 1.94 | 412.7 | 18 | 0(0/0) | 1.0 | 18/18/18 |  |  |  | 5.93408203125 |  |
| A | `fenix-prototype` | baseline | **pass** | done | 1 | 1560061 | 17159 | 1.81 | 432.7 | 18 | 0(0/0) | 1.0 | 18/18/18 |  |  |  | 3.3251953125 |  |
| A | `fix-fasttrack-freeze-branch-preservation` | baseline | **pass** | done | 1 | 11829751 | 78597 | 9.30 | 492.6 | 6 | 0(0/0) | 1.0 | 6/6/6 |  |  |  | 3.76416015625 |  |
| R | `add-code-review-agent-and-quality-tab` | baseline | **pass** | done | 1 | 19151857 | 207167 | 17.75 | 3655.5 | 23 | 0(0/0) | 1.0 | 23/24/23 |  | 是 |  | 1.15185546875 |  |
| R | `add-cost-observability` | baseline | **pass** | done | 3 | 39262595 | 287296 | 31.33 | 6688.5 | 11 | 0(0/0) | 1.0 | 11/11/11 |  |  |  | 3.17041015625 |  |
| R | `add-spec-archive` | baseline | **pass** | done | 1 | 20291634 | 192251 | 17.84 | 3835.8 | 15 | 0(0/0) | 1.0 | 15/15/15 |  | 是 |  | 3.17041015625 |  |
| R | `add-v3-spec-detail-page` | baseline | **pass** | done | 2 | 24248720 | 184155 | 19.24 | 2774.8 | 24 | 0(0/0) | 1.0 | 24/24/24 |  | 是 |  | 3.17041015625 |  |
| R | `add-verify-contract-autodraft` | baseline | **fail** | done | 1 | 6927238 | 110177 | 7.86 | 1834.0 | 23 | 11(0/11) | 0.5217 | 12/12/23 |  | 是 |  | 1.15185546875 |  |
| R | `fix-mobile-breakpoint-hook-tables` | baseline | **pass** | done | 1 | 26927774 | 122875 | 17.92 | 2734.7 | 7 | 0(0/0) | 1.0 | 14/14/14 |  | 是 |  | 1.21826171875 |  |
| R | `fix-mobile-overview-tiles` | baseline | **pass** | done | 1 | 1367290 | 11616 | 1.25 | 2174.1 | 8 | 0(0/0) | 1.0 | 8/8/8 |  | 是 |  | 0.97021484375 | 重放未产出验证报告（未达验证段） |
| R | `fix-mobile-touch-disclosure` | baseline | **pass** | done | 1 | 18189374 | 166900 | 14.66 | 4206.2 | 15 | 0(0/0) | 1.0 | 16/16/16 |  |  |  | 1.87890625 |  |
| R | `fix-provider-transient-backoff` | baseline | **pass** | done | 1 | 8350469 | 86446 | 7.72 | 2334.4 | 16 | 0(0/0) | 1.0 | 16/17/16 |  |  |  | 2.12841796875 |  |
| R | `fix-provider-transient-backoff` | baseline | **pass** | done | 1 | 3642432 | 30184 | 3.06 | 2794.8 | 16 | 0(0/0) | 1.0 | 16/16/16 |  |  |  | 0.95556640625 |  |
| R | `fix-provider-transient-backoff` | baseline | **pass** | done | 2 | 50244149 | 223440 | 33.15 | 4656.5 | 16 | 0(0/0) | 1.0 | 16/17/16 |  |  |  | 5.3203125 |  |
| R | `v2-run-stream-modal` | baseline | **fail** | testing | 1 | 28570003 | 169210 | 20.30 | 7209.0 | 17 | 17(13/4) | 0.0 | 13/13/18 |  |  |  |  |  |
| R | `v2-run-stream-modal` | baseline | **fail** | done | 2 | 27964123 | 249664 | 24.06 | 5477.8 | 17 | 13(13/0) | 0.2353 | 18/18/18 |  |  |  | 4.126953125 |  |
| R | `v2-run-stream-modal` | baseline | **fail** | done | 2 | 32197068 | 247564 | 25.59 | 5928.4 | 17 | 12(12/0) | 0.2941 | 18/18/18 |  |  |  | 0.8916015625 |  |
| R | `v2-run-stream-modal` | baseline | **fail** | done | 2 | 16766391 | 148072 | 14.65 | 2375.1 | 17 | 12(12/0) | 0.2941 | 18/18/18 |  |  |  | 0.78466796875 |  |
| S | `add-design-md-governance` | baseline | **pass** | done | 1 | 8358068 | 113253 | 8.44 | 1493.5 | 21 | 0(0/0) | 1.0 | 21/21/21 |  |  |  | 3.1259765625 |  |
| S | `add-design-md-governance` | baseline | **pass** | done | 3 | 10210597 | 140241 | 10.54 | 2914.8 | 21 | 0(0/0) | 1.0 | 21/21/21 |  |  |  | 2.66845703125 |  |
| S | `add-design-md-governance` | baseline | **pass** | done | 2 | 8207223 | 123474 | 9.49 | 1723.9 | 21 | 0(0/0) | 1.0 | 21/21/21 |  |  |  | 1.15185546875 |  |
| S | `add-knowledge-anchor-lint-and-prune` | baseline | **pass** | done | 1 | 760322 | 10311 | 0.92 | 282.6 | 14 | 0(0/0) | 1.0 | 14/14/14 |  |  |  | 4.67578125 |  |
| S | `add-task-artifact-ownership-gate` | baseline | **pass** | done | 1 | 3729551 | 74721 | 4.63 | 1513.5 | 16 | 0(0/0) | 1.0 | 16/16/16 |  |  |  | 5.234375 |  |
| S | `add-task-artifact-ownership-gate` | baseline | **pass** | done | 1 | 6734147 | 94829 | 6.84 | 3855.6 | 16 | 0(0/0) | 1.0 | 16/16/16 |  |  |  | 3.06591796875 |  |
| S | `add-task-artifact-ownership-gate` | baseline | **pass** | done | 1 | 5795144 | 81296 | 6.08 | 3455.2 | 16 | 0(0/0) | 1.0 | 16/16/16 |  |  |  | 2.5439453125 |  |
| S | `evo-add-regression-empty-result-failclosed` | baseline | **pass** | done | 1 | 8026697 | 64355 | 6.41 | 2764.7 | 13 | 0(0/0) | 1.0 | 13/13/13 |  |  |  | 3.619140625 |  |
| S | `evo-add-self-review-dsh-events-dedup` | baseline | **pass** | done | 1 | 1919272 | 26272 | 2.15 | 632.7 | 6 | 0(0/0) | 1.0 | 6/6/6 |  |  |  | 1.46533203125 |  |
| S | `evo-add-verification-report-commit-on-write` | baseline | **pass** | done | 1 | 2160410 | 34364 | 2.88 | 432.6 | 10 | 0(0/0) | 1.0 | 10/10/10 |  |  |  | 2.552734375 |  |
| S | `evo-align-codefix-skip-reason-enum` | baseline | **pass** | done | 1 | 4803179 | 40625 | 4.20 | 2674.7 | 10 | 0(0/0) | 1.0 | 10/10/10 |  |  |  | 2.5400390625 |  |
| S | `evo-fix-crossday-recurrence-fingerprint-normalization` | baseline | **pass** | done | 1 | 1656986 | 25221 | 1.82 | 222.4 | 9 | 0(0/0) | 1.0 | 9/9/9 |  |  |  | 4.23779296875 |  |
| S | `evo-fix-evolution-push-remote-probe-skip` | baseline | **pass** | done | 1 | 3379232 | 61336 | 4.08 | 993.2 | 8 | 0(0/0) | 1.0 | 8/8/8 |  |  |  | 2.0712890625 |  |
| S | `evo-review-night-window-resume-hardening` | baseline | **pass** | done | 1 | 5629873 | 79916 | 6.04 | 1343.5 | 8 | 0(0/0) | 1.0 | 8/8/8 |  |  |  | 3.32568359375 |  |

## 按臂汇总（首轮口径：非 rerun、非 infra、verdict∈{pass,fail}）

| arm | runs | 有效格 | first_pass_rate | 场景保持率均值 | rounds p50/p90 | 墙钟 p50 s | tokens p50 | breaker | blocked 停靠 | ruler-mismatch |
|---|---|---|---|---|---|---|---|---|---|---|
| baseline | 45 | 40 | 0.85 | 0.907 | 1/2.0 | 1834.0 | 5830257.0 | 0.0465 | 1 | 0 |
| ↳ A 组 | | 12 | 0.8333 | | | | | | | |
| ↳ R 组 | | 14 | 0.7143 | | | | | | | |
| ↳ S 组 | | 14 | 1.0 | | | | | | | |

成本（沙箱 STATE `_cost_usd` 合计，44/45 格有读数）：**$387.82**，中位 $5.59/格


## 结局分布

| 指标 | 值 |
|---|---|
| total_runs | 45 |
| verdict_pass | 35 |
| verdict_fail | 10 |
| infra_failures | 3 |
| rerun_count | 2 |
| verdict_ruler_mismatch | 0 |
| verdict_ruler_invalid | 0 |
| verdict_framework_error | 0 |
| blocked_parked | 1 |
| daemon 终态分布 | {'done': 41, 'testing': 2, 'implementing': 1, 'implemented': 1} |

## 可重复性（噪声底线）

- 重复格 6（运行 18）：格级 verdict 一致率 **0.8333**；场景保持率组内 SD **0.1019**（组间 0.3002）；rounds 组内 SD 0.2629；墙钟组内 SD 921.9

| 组 | spec | verdicts | 保持率 | rounds | 终态 |
|---|---|---|---|---|---|
| S | `add-design-md-governance` | ['pass', 'pass', 'pass'] | [1.0, 1.0, 1.0] | [1, 3, 2] | ['done', 'done', 'done'] |
| A | `add-fenix-dsh-bundle` | ['fail', 'pass', 'pass'] | [0.0, 1.0, 1.0] | [0, 0, 0] | ['testing', 'done', 'done'] |
| S | `add-task-artifact-ownership-gate` | ['pass', 'pass', 'pass'] | [1.0, 1.0, 1.0] | [1, 1, 1] | ['done', 'done', 'done'] |
| A | `fenix-prototype` | ['pass', 'pass', 'pass'] | [1.0, 1.0, 1.0] | [1, 1, 1] | ['done', 'done', 'done'] |
| R | `fix-provider-transient-backoff` | ['pass', 'pass', 'pass'] | [1.0, 1.0, 1.0] | [1, 1, 2] | ['done', 'done', 'done'] |
| R | `v2-run-stream-modal` | ['fail', 'fail', 'fail'] | [0.2353, 0.2941, 0.2941] | [2, 2, 2] | ['done', 'done', 'done'] |

> 二元 verdict n=30 配对的 95% CI 半宽约 ±15–20 点（取决于不一致对数）；单次 n=30 无法证明比这更细的无回归——重构类实验以连续辅指标与重复运行为主（协议 §5.2/§5.3）。
