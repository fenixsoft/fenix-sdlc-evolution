# SWE-bench 任务执行
<!-- knowledge: capability=swebench-executor rev=1
     sources=spec/changes/build-ablation-eval-harness -->

把 SWE-bench Verified 任务接到 fenix 流程上作外部尺：按官方环境语义装配
任务仓，problem_statement 走 fenix-new 简化流程实现，以官方测试判定语义
裁决，消除自证偏差。

## 规则

- 任务池取自 `data/path1/selected30.json`（SWE-bench Verified 分层抽选 30
  条，9 仓库、2022–2023、F2P 中位 1）；`--instance <instance_id>` 定向执行，
  未知实例在环境装配前显式失败，不产运行记录。
- 执行流程：base_commit 检出 worktree 到 `evaluation/sandboxes/swe/<instance_id>/`
  → 按 environment_setup_commit 装配依赖（pip 安装，装配日志落沙箱
  setup.log；Python 版本按任务 version 字段探测可用解释器 `python3.x`，
  不可用时记录降级）→ problem_statement 经外科医生车道走 fenix-new 简化
  流程（需求→SPEC→实现→验证）→ 按 FAIL_TO_PASS / PASS_TO_PASS 跑 pytest
  判定。
- 官方判定语义：FAIL_TO_PASS 全部通过且 PASS_TO_PASS 零回归才判
  verdict=pass；verdict=fail 时至少一条 FAIL_TO_PASS 未通过。
- 结果 JSON 写 `evaluation/runs/<instance_id>.baseline.<ts>.json`，必含字段
  instance_id / fail_to_pass_result / pass_to_pass_result / verdict / tokens /
  wallclock / setup_commit。
- 退出码约定与重放调度器一致：0=判定过，3=判定不过，1=基架错误，
  2=infra 失败。
- `--keep-sandbox` 保留执行后沙箱供排查，默认清理。

## 代码锚点

- 主实现：`evaluation/run_swebench.py`
- 单源符号：`load_instance`（任务装载）、`setup_env`（环境装配）、
  `judge`（F2P/P2P 判定）
- 消费方：`evaluation/aggregate_metrics.py`（聚合 runs 记录）；数据源
  `data/path1/selected30.json`
- 守卫测试：SPEC 验收场景（spec/changes/build-ablation-eval-harness/specs.md
  场景 5）与验证链 swebench-* 场景（同目录 verification-report.md）

## 溯源

- 2026-12-04 build-ablation-eval-harness（spec/changes/build-ablation-eval-harness/） — 新建：环境装配、fenix-new 流程驱动、官方判定语义与结果记录契约
