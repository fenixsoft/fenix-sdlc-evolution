# 设计：消融评测基架

## 总体架构：外科医生 / 患者分离

- **患者（patient）**：被测任务环境。Path 2 = fenixd 历史合并提交的父提交检出（git 历史完整，30/30 已验证可解析）；Path 1 = SWE-bench 任务的 base_commit 检出 + environment_setup_commit 环境。
- **外科医生（surgeon）**：当前 fenixd 框架检出（钉扎 commit 记录进每次运行清单）+ 消融臂（配置覆盖与/或 git apply 补丁）。外科医生驱动 daemon 在患者沙箱上完成 SPEC 实现-验证-合流全流程。
- 患者与外科医生物理隔离：患者树是独立 worktree（`evaluation/sandboxes/<spec>/`），外科医生不写 fenixd 主树。

## 目录约定

```
evaluation/
  build_sandboxes.py     # T1 患者沙箱构建器
  run_replay.py          # T2 重放调度器
  run_swebench.py        # T3 SWE-bench 执行器
  aggregate_metrics.py   # T4 度量聚合器
  bootstrap_ci.py        # T4 统计工具
  arms/                  # T2 消融臂定义
    arms.yaml            #   臂清单（config_overrides / patch 文件 / 描述）
    wo_attribution.patch #   w/o 四分类归因
    wo_verify_engine.patch
    wo_regression.cfg    #   配置型臂用 cfg 覆盖片段
    wo_distill.patch
    vanilla_fasttrack.cfg
  sandboxes/             # 运行时生成，gitignore
  runs/                  # 运行记录（runs/*.json，带 arm 标签），gitignore
  smoke_report.md        # T5 冒烟报告（入库）
```

## 消融臂定义（6 臂，本 SPEC 只实现机制与冒烟）

| 臂 | 机制关闭方式 | 可度量任务集 |
|---|---|---|
| baseline | 无 | 全部 60 |
| wo_attribution | patch：planner-judge 归因退化为二元 pass/fail，撤销证据要件门 | R/A 组 20 |
| wo_verify_engine | patch：场景执行改走 LLM 判定路径 | 全部 Path 2 |
| wo_regression | cfg：admin.regression.enabled=false | 有下游触碰任务 |
| wo_distill | patch：归档蒸馏停用 | knowledge_n>0 的 18 条 Path 2（按 data/path2/snapshot_manifest.json 实测计数） |
| vanilla_fasttrack | cfg：全部派发走 fast-track（无并行出题/无 spec-review 车道） | 全部 |

臂补丁以 `git apply --check` 幂等校验；配置型臂用 cfg 覆盖片段合并进沙箱 config.yaml。arms.yaml 是唯一臂清单事实源，run_replay.py 消费它。

## 判定器

- Path 2：重放结束后以归档 `verification-report.md` 的场景集为冻结尺（外部于消融臂，构造上无污染）：比对场景名级 pass/fail，输出 `{spec, arm, scenario_pass_set, verdict, rounds, tokens, wallclock, attribution_dist}`。
- Path 1：SWE-bench 官方判定语义——FAIL_TO_PASS 全过且 PASS_TO_PASS 无回归才判过；输出与官方 log 解析器同构的结果 JSON。
- 判定器不读外科医生内部状态，只读产物与运行记录（与 fenixd judge 独立性同构）。

## 卫生条件（照抄 HoH 纪律）

1. 每格（任务×臂）一次运行；infra 层失败（网络/配额/环境装配）允许替换重跑一次，重跑记录进运行清单。
2. 外科医生 commit、臂定义、配置、模型路由在实验前冻结进 runs/manifest.json。
3. 沙箱 runs 带 arm 标签，禁止跨臂挑优。
4. 配置冻结由构建器落盘校验（沙箱 config.yaml 的 sha256 记录进运行记录）。

## 统计与判定

- `bootstrap_ci.py`：配对 bootstrap（B=10000，重采样任务格）输出均值差 CI。
- 判定规则（预注册）：主指标差 ≥2 分且 CI 不跨零 → 机制显著；否则该机制降级为 fast-track 证据（框架裁剪候选），不追问 p 值。
- 预算对齐比较：报告「等 token 预算下的通过率」与「等通过率下的 token」，双口径都入报告。

## 冒烟验证范围（T5）

- Path 2：S 组 `evo-align-codefix-skip-reason-enum`（患者 e252e6b09f）+ R 组 `fix-provider-transient-backoff`（患者 4948285406），baseline 臂各一次。
- Path 1：`django__django-15863` + `sympy__sympy-23950`（各最小 F2P=1）。
- 冒烟产出的 smoke_report.md 记录：每格成败、token、wallclock、判定一致性、发现的基架缺陷清单。
- 冒烟的 Path 2 重放允许「判定不过」——那本身是有效信号（重放保真度数据），不视为基架失败；基架失败的定义是：运行记录缺失、判定器无法产出结果、或沙箱构建不完整。
