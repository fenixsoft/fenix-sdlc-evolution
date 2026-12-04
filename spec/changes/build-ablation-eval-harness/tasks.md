# Tasks: build-ablation-eval-harness — 消融评测集构建与重放基架

## Deliverables

```yaml
- path: evaluation/build_sandboxes.py
  kind: new
- path: evaluation/run_replay.py
  kind: new
- path: evaluation/run_swebench.py
  kind: new
- path: evaluation/aggregate_metrics.py
  kind: new
- path: evaluation/bootstrap_ci.py
  kind: new
- path: evaluation/arms/arms.yaml
  kind: new
- path: evaluation/arms/wo_attribution.patch
  kind: new
- path: evaluation/arms/wo_verify_engine.patch
  kind: new
- path: evaluation/arms/wo_distill.patch
  kind: new
- path: evaluation/arms/wo_regression.cfg
  kind: new
- path: evaluation/arms/vanilla_fasttrack.cfg
  kind: new
- path: evaluation/smoke_report.md
  kind: new
- path: evaluation/README.md
  kind: modify
  note: 基于 seed 提交已入库的 README 骨架扩充（模块表/用法/退出码/臂表）
- path: docs/help/guides/ablation-protocol.md
  kind: modify
  note: 与实现同步定稿（目录/命令/字段名以实现为准）
- path: docs/help/reference/metrics-dictionary.md
  kind: modify
  note: 与实现同步定稿（P0 字段字典）
```

## 1. 患者沙箱构建器

- [x] 1.1 编写 `evaluation/build_sandboxes.py`：读 `data/path2/snapshot_manifest.json`，对每条目在 `evaluation/sandboxes/<spec>/` 构建患者沙箱——`git worktree add` 到 manifest 的 patient 提交、从 fenixd 主树归档 `spec/archive/<dir>/` 复制四件套（proposal.md/design.md/specs//tasks.md，归档目录名为日期前缀，经 snapshot_manifest 条目的 `dir` 字段映射；归档中无 request.md，不复制）进沙箱 `spec/changes/<spec>/`、按条目 knowledge_tree 回置 P 期知识快照（knowledge_n=0 的 Sep 患者写 `knowledge_absent: true` 跳过）、生成沙箱 `.fenix/config.yaml`（复制工程根 `.fenix/config.yaml`，改写 project.root 指向沙箱、worktree.base_dir 用沙箱内路径）。支持 `--group R|A|S`、`--only <逗号分隔 spec>`、`--force`（删除重建）、`--validate`（校验已有沙箱完整性：HEAD 提交一致 + 四件套存在 + config 可解析）。已存在且完整时默认跳过输出 `skipped`。患者只读纪律写进文件头注释：患者树不得手改，一切改动经外科医生车道。构建摘要 JSON 输出 stdout（built/skipped/failed 计数与失败原因）。

## 2. 重放调度器与消融臂

- [x] 2.1 编写 `evaluation/arms/arms.yaml`：6 臂唯一事实源（baseline/wo_attribution/wo_verify_engine/wo_regression/wo_distill/vanilla_fasttrack），每臂声明 mechanism 关闭方式（config_overrides 文件或 patch 文件）、适用任务集约束（如 wo_distill 仅 knowledge_n>0）、制作说明注释。编写 `evaluation/arms/wo_regression.cfg`（admin.regression.enabled=false）与 `evaluation/arms/vanilla_fasttrack.cfg`（派发全走 fast-track：关闭并行出题与 spec-review 车道）。在 fenixd 外科医生检出（当前 HEAD）上制作 `evaluation/arms/wo_attribution.patch`（planner-judge 归因退化为二元 pass/fail、撤销证据要件门）、`evaluation/arms/wo_verify_engine.patch`（场景执行改走 LLM 判定路径，等价 use_new_verifier=false 强制）、`evaluation/arms/wo_distill.patch`（归档蒸馏停用），patch 制作后 `git apply --check` 与 `git apply --reverse --check` 双向幂等校验，校验记录写进 arms.yaml 注释。
- [x] 2.2 编写 `evaluation/run_replay.py`：子命令 `--list-arms`（打印臂清单）、`--check-arm <臂> --sandbox <spec>`（patch 型臂在该沙箱对应外科医生检出上做 `git apply --check` 幂等校验）、`--arm <臂> --spec <spec> --timeout <秒>`（执行重放）。执行流程：读沙箱 manifest 锚点 → 外科医生准备（arm 的 cfg 合并进沙箱 config.yaml / patch 应用到外科医生检出副本，外科 commit 与配置 sha256 记录）→ 在沙箱上驱动 fenixd daemon 完成 SPEC 派发-实现-验证-合流 → 判定器按归档冻结场景集做场景名级 pass/fail 比对（不读外科医生内部状态，只读产物与运行记录）→ 写运行记录 `evaluation/runs/<spec>.<arm>.<ts>.json`（字段 arm/spec/patient_commit/scenario_results/verdict/rounds/tokens/wallclock/config_sha256/model_routing）。退出码约定 0=判定过、3=判定不过（有效信号）、1=基架错误、2=infra 失败（允许按协议替换重跑一次并在记录中标记 rerun）。

## 3. SWE-bench 执行器

- [x] 3.1 编写 `evaluation/run_swebench.py`：读 `data/path1/selected30.json`，子命令 `--instance <instance_id>`、`--timeout <秒>`、`--keep-sandbox`。流程：base_commit worktree 检出到 `evaluation/sandboxes/swe/<instance_id>/` → 按 environment_setup_commit 装配依赖（pip 安装，装配日志落沙箱 setup.log；Python 版本按任务 version 字段探测可用解释器 `python3.x`，不可用时记录降级）→ 将 problem_statement 经外科医生车道走 fenix-new 简化流程（需求→SPEC→实现→验证）→ 按 FAIL_TO_PASS/PASS_TO_PASS 跑 pytest 判定（F2P 全过且 P2P 零回归才 verdict=pass）→ 结果 JSON 写 `evaluation/runs/<instance_id>.baseline.<ts>.json`（字段 instance_id/fail_to_pass_result/pass_to_pass_result/verdict/tokens/wallclock/setup_commit）。退出码约定与重放调度器一致。

## 4. 度量聚合器与统计工具

- [x] 4.1 编写 `evaluation/aggregate_metrics.py`：输入 `--runs <目录> --out <json>`，聚合 P0 指标——SPEC 级 first_pass_rate（首轮判定过占比）、rework_loop_tokens（判定不过格的 token 分布）、attribution_dist（归因分布，来自运行记录 scenario_results）、breaker_rate（熔断占比）、周期级 counts（运行总数/infra 失败数/rerun 数）；预算对齐双口径（等 token 通过率、等通过率 token）以字段输出。runs 目录为空时报错退出码非 0；单条记录字段缺失时跳过并 stderr 警告。
- [x] 4.2 编写 `evaluation/bootstrap_ci.py`：配对 bootstrap（B=10000、固定种子 42）计算两臂均值差 95% CI；`--demo` 模式内置自校验数据并打印点估计与 CI（重复运行结果一致）。预注册判定规则写进文件头注释：主指标差 ≥2 且 CI 不跨零=机制显著，否则降级为 fast-track 证据。

## 5. 冒烟验证与文档定稿

- [x] 5.1 执行冒烟 4 格并编写 `evaluation/smoke_report.md`：Path 2 = S 组 `evo-align-codefix-skip-reason-enum` 与 R 组 `fix-provider-transient-backoff` 各跑 baseline 一次；Path 1 = `django__django-15863` 与 `sympy__sympy-23950` 各跑 baseline 一次。报告记录每格成败/判定/token/wallclock、判定一致性核对、暴露并修复的基架缺陷清单；重放判定不过不视为基架失败（记录为保真度信号），基架失败定义=运行记录缺失/判定器无法产出/沙箱构建不完整。
- [x] 5.2 编写 `evaluation/README.md`（模块用法、目录约定、退出码约定、消融臂表）并将 `docs/help/guides/ablation-protocol.md`、`docs/help/reference/metrics-dictionary.md` 与实现差异同步定稿：协议以实现为准修订目录/命令/字段名/卫生条件操作化条目，度量文档给出 P0 字段字典与口径。

## 验证修复（原地打回第 2 轮）

- [x] 先复核失败有效性：逐条核对 `spec/changes/build-ablation-eval-harness/verification-report.md` 中失败场景的期望断言（状态字面量/选择器/前置数据）与产品实际行为是否相符——断言与产品不符属场景缺陷，修场景文件；确属产品行为不符才修产品代码（复核结论：场景期望「坏记录跳过+stderr 警告+退出码 0+仍产出 metrics JSON」与 tasks.md 4.1『单条记录字段缺失时跳过并 stderr 警告』契约及 aggregate_metrics.py docstring 必填字段条款一致，属真实产品缺陷，非场景缺陷）
- [x] 按复核结论修复：场景缺陷改场景文件，真实产品 Bug 改产品代码（产品修复：aggregate_metrics.py load_runs 增 record_defect 必填字段校验（verdict 非空字符串），缺字段/非法坏记录复用既有 stderr 警告路径跳过，不再静默计入 total_runs 与 unknown 臂；修复经 code-fix batch 6f05530 合流在本轮产物在位，本轮复核确认覆盖派单失败签名全部要点）
- [x] 修复后重跑验证确认通过（最小真机探针：对修复后产物 aggregate_metrics.py sha256=96ac5e2ab56d 真实执行坏记录容错路径——stderr 警告关键词命中 跳过/broken/警告、total_runs=1（坏记录不再虚增）、unknown 幽灵臂消失、退出码 0、metrics JSON 产出、空目录路径 rc=2 无回归；探针签名与派单指纹 e16743cf128e 不一致；全场景重验由验证链承担；证据 .fenix/verify-evidence/build-ablation-eval-harness/probe_aggregate_result.json）
- 派单失败指纹（受理比对基线）：aggregate-malformed-record-tolerated=e16743cf128e
- 修复申报探针义务（judge-repair-claim-gate）：product 修复申报前MUST 对被修场景做最小真机探针（针对修复后产物——重建/重载后实例或构建，不得对未加载修复的旧实例取证），并按 .fenix-run-result.json `verification.repair_probe` 字段（scenario_id/fingerprint/matches_dispatch）附探针签名与上述派单指纹的一致性标注；探针复现派单指纹不得申报成功（受理指纹门将拒收）
