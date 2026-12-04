# 重放调度与消融臂
<!-- knowledge: capability=replay-scheduling rev=1
     sources=spec/changes/build-ablation-eval-harness -->

把「患者沙箱 × 消融臂」组合成一格可复现实验：外科医生在患者树上驱动
fenixd daemon 走完 SPEC 派发-实现-验证-合流，判定器按冻结场景集出裁决，
运行记录带臂标签落盘。

## 规则

- 臂清单唯一事实源是 `evaluation/arms/arms.yaml`，重放调度器消费它定义全部
  合法臂；固定 6 臂：

| 臂 | 关闭方式 | 适用任务集 |
| --- | --- | --- |
| baseline | 无 | 全部 60 |
| wo_attribution | patch：planner-judge 归因退化二元、撤证据要件门 | R/A 组 20 |
| wo_verify_engine | patch：场景执行改走 LLM 判定路径 | 全部 Path 2 |
| wo_regression | cfg：admin.regression.enabled=false | 有下游触碰任务 |
| wo_distill | patch：归档蒸馏停用 | knowledge_n>0 的 18 条 Path 2 |
| vanilla_fasttrack | cfg：全走 fast-track（无并行出题/无 spec-review） | 全部 |

- patch 型臂施加于外科医生检出副本；cfg 型臂以覆盖片段合并进沙箱
  config.yaml。
- patch 型臂必须通过 `git apply --check` 与 `git apply --reverse --check`
  双向幂等校验（校验记录留在 arms.yaml 注释）；`--check-arm` 可对指定沙箱
  重复执行该校验。
- 子命令：`--list-arms`（打印臂清单）、`--check-arm <臂> --sandbox <spec>`、
  `--arm <臂> --spec <spec> --timeout <秒>`（执行重放）。
- 运行记录写 `evaluation/runs/<spec>.<arm>.<ts>.json`，必含字段
  arm / spec / patient_commit / scenario_results / verdict / rounds / tokens /
  wallclock / config_sha256 / model_routing；config_sha256 与沙箱
  config.yaml 实际哈希一致。
- 判定器以归档 `verification-report.md` 的场景集为冻结尺，做场景名级
  pass/fail 比对；判定器不读外科医生内部状态，只读产物与运行记录。
- 未知臂名快速显式失败（退出码 1，基架错误语义），不启动重放、不产记录。
- 退出码约定（与 SWE-bench 执行器一致）：0=判定过，3=判定不过（有效
  信号），1=基架错误，2=infra 失败（按协议允许替换重跑一次并在记录中
  标记 rerun）。

## 代码锚点

- 主实现：`evaluation/run_replay.py`
- 单源符号：`load_arms`（臂清单装载）、`prepare_surgeon`（臂施加）、
  `drive_daemon`（daemon 驱动）、`judge`（冻结尺判定）
- 消费方：`evaluation/aggregate_metrics.py`（聚合 runs 记录）；臂定义
  `evaluation/arms/arms.yaml`
- 守卫测试：SPEC 验收场景（spec/changes/build-ablation-eval-harness/specs.md
  场景 3/4）与验证链 list-arms / check-arm / replay-* 场景（同目录
  verification-report.md）

## 溯源

- 2026-12-04 build-ablation-eval-harness（spec/changes/build-ablation-eval-harness/） — 新建：6 臂清单与施加机制、重放执行流、冻结尺判定、运行记录契约与退出码语义
