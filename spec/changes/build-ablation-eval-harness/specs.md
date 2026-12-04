# 验收场景

## 场景 1：患者沙箱批量构建 30/30

**给定** `data/path2/snapshot_manifest.json` 存在 30 条精确锚点
**当** 运行 `python3 evaluation/build_sandboxes.py --group S --only evo-align-codefix-skip-reason-enum,add-task-artifact-ownership-gate`
**则** 退出码 0；`evaluation/sandboxes/` 下生成 2 个患者沙箱；每个沙箱内 `spec/changes/<spec>/` 四件套存在、`git log -1` 指向 manifest 中的患者提交、沙箱 config.yaml 存在；输出 JSON 摘要 `built: 2, failed: 0`。

## 场景 2：沙箱构建全量幂等

**当** 连续两次运行 `python3 evaluation/build_sandboxes.py --group A`
**则** 两次退出码均 0；第二次输出 `skipped: 10`（已存在的沙箱跳过不重建，除非 `--force`）。

## 场景 3：消融臂清单与补丁可应用

**当** 运行 `python3 evaluation/run_replay.py --list-arms`
**则** 输出 6 个臂（baseline、wo_attribution、wo_verify_engine、wo_regression、wo_distill、vanilla_fasttrack），每个臂带 config_overrides 或 patch 字段；
**且** 对任一已有沙箱运行 `python3 evaluation/run_replay.py --check-arm wo_attribution --sandbox evo-persist-stray-escalation-clock` 退出码 0（`git apply --check` 通过，幂等可重复执行）。

## 场景 4：重放冒烟运行产出完整运行记录

**当** 运行 `python3 evaluation/run_replay.py --arm baseline --spec evo-align-codefix-skip-reason-enum --timeout 3600`
**则** 退出码 0 或 3（3=重放判定不过，属有效信号）；`evaluation/runs/` 生成 `<spec>.<arm>.<ts>.json`，含字段 `arm/spec/patient_commit/scenario_results/verdict/tokens/wallclock/config_sha256`；config_sha256 与沙箱 config.yaml 实际哈希一致。

## 场景 5：SWE-bench 执行器判定与官方语义一致

**当** 运行 `python3 evaluation/run_swebench.py --instance sympy__sympy-23950 --timeout 3600`
**则** 退出码 0 或 3；结果 JSON 含 `instance_id/fail_to_pass_result/pass_to_pass_result/verdict`；若 verdict=pass 则 FAIL_TO_PASS 全部通过且 PASS_TO_PASS 零回归，若 verdict=fail 则至少一条 FAIL_TO_PASS 未通过。

## 场景 6：度量聚合器输出 P0 字段

**当** `evaluation/runs/` 存在至少 1 条运行记录时运行 `python3 evaluation/aggregate_metrics.py --runs evaluation/runs --out evaluation/metrics.json`
**则** 退出码 0；metrics.json 含 SPEC 级字段（first_pass_rate/rework_loop_tokens/attribution_dist/breaker_rate）与运行清单计数；对空 runs 目录退出码非 0 且输出明确错误。

## 场景 7：bootstrap 置信区间

**当** 运行 `python3 evaluation/bootstrap_ci.py --demo`
**则** 输出配对 bootstrap（B=10000）的均值差点估计与 95% CI，且对同一输入重复运行结果一致（固定种子）。

## 场景 8：冒烟报告入库

**当** T5 完成后
**则** `evaluation/smoke_report.md` 存在，含 4 个冒烟格（2 重放 + 2 SWE-bench）各自的成败、token、wallclock、判定结果与基架缺陷清单。
