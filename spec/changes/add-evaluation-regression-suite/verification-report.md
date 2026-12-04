# 验证报告：add-evaluation-regression-suite

> ⚠️ 本报告由框架于 2026-12-04T17:56:57Z 自动合成（裁决 Agent 未写报告，已由框架合成），内容为结构化验证产物（report.json / .fenix-run-result.json）的忠实渲染。
> 报告时效标记（判定本报告是否属上一轮）：合成源轮次指纹：report.json@2026-12-04T17:56:57.249527+00:00+run-result@mtime1796407017319731662

## 结论：✅ 通过（verified）

**状态：verified — 15/15 场景通过，0 失败，0 错误（全部场景通过）**

全绿快道: 15/15 场景通过、0 失败 0 警告——无分类对象，跳过 judge 机械 verified

| 指标 | 数量 |
| --- | --- |
| 通过 | 15 |
| 失败 | 0 |
| 错误 | 0 |
| 产品 Bug | 0 |
| 本链增量 Token（输入） | 1.73M |
| 本链增量 Token（输出） | 0.06M |


## 场景结果

| 场景 | 描述 | 状态 | 失败断言 | 分类 |
| --- | --- | --- | --- | --- |
| tests-suite-skeleton-and-tool-binding | pytest 套件骨架落位：六个交付文件在场（conftest + 按工具分文件的契约用例），且各分文件以黑盒形态绑定对应工具（引用 evaluation/<tool>.py 文件名在案，design.md D1 黑盒 CLI 契约测试裁决）、aggregate 用例自造 tmp 夹具不依赖 evaluation/runs 实验残留（design.md 夹具条款）。契约出处 spec/changes/add-evaluation-regression-suite/tasks.md Deliverables 与任务 1.1/1.2/2.1/2.2。 | pass | 0/14 | - |
| aggregate-metrics-empty-runs-error-contract | aggregate_metrics.py 空 runs 目录错误契约（实机锚定 2026-12-05）：空目录聚合退出码 2 并向 stderr 输出「错误: runs 目录为空」，且不产出静默空 metrics 文件（knowledge/metrics-aggregation：不产出静默空指标；design.md D2 用例 1）。契约出处 evaluation/aggregate_metrics.py:55-73（sys.exit(2)）。 | pass | 0/5 | - |
| aggregate-metrics-bad-record-tolerance | aggregate_metrics.py 坏记录容错契约（实机锚定 2026-12-05）：含 1 条缺 verdict 坏记录 + 1 条合法记录的 runs 目录聚合退出码 0，stderr 出现「警告: 跳过」并点名 verdict 字段（design.md D2 用例 2：跳过坏记录 + stderr 警告）；stdout JSON total_runs=1 证明坏记录不静默计入、正常记录仍聚合。契约出处 evaluation/aggregate_metrics.py:42-74（record_defect / load_runs）。 | pass | 0/5 | - |
| aggregate-metrics-normal-fixture-p0-fields | aggregate_metrics.py 正常夹具聚合契约（实机锚定 2026-12-05）：2 条合法 baseline 记录聚合退出码 0，metrics JSON 的 SPEC 级臂桶含全部 P0 字段（first_pass_rate / rework_loop_tokens / attribution_dist / breaker_rate）、周期级 counts 五字段在位（design.md D2 用例 3）。契约出处 evaluation/aggregate_metrics.py:147-160（臂桶字段）与 :194-201（period_level）。 | pass | 0/5 | - |
| bootstrap-demo-contract-and-idempotency | bootstrap_ci.py --demo 自检契约与幂等性（实机锚定 2026-12-05）：--demo 退出码 0，stdout JSON 含点估计 point_estimate、置信区间 ci95 与「预注册判定」行，B=10000 / seed=42（tasks.md 1.2）；连续两次运行输出逐字节一致（幂等契约，cmp 判定）。契约出处 evaluation/bootstrap_ci.py:77-113 与 README「退出码约定」段。 | pass | 0/8 | - |
| build-sandboxes-validate-default-state | build_sandboxes.py --validate 沙箱全缺省态校验契约（实机锚定 2026-12-05，验证树无 evaluation/sandboxes/）：--group S --validate 退出码 1（基架错误档），stdout failures JSON 逐条报「沙箱目录不存在」且 invalid 计数非零、built=0（只校验不构建，禁触真实构建路径——design.md D3）。契约出处 evaluation/build_sandboxes.py:318-379 与 design.md D2 评审实测注记。 | pass | 0/4 | - |
| run-replay-list-arms-contract | run_replay.py --list-arms 清单契约（实机锚定 2026-12-05）：退出码 0，stdout 逐行列出 arms/arms.yaml 唯一事实源的 6 臂名——baseline / wo_attribution / wo_verify_engine / wo_regression / wo_distill / vanilla_fasttrack（tasks.md 2.1）。契约出处 evaluation/run_replay.py:526-528 与 evaluation/arms/arms.yaml。 | pass | 0/7 | - |
| run-replay-missing-args-fail-closed | run_replay.py 缺参 fail-closed 契约（实机锚定 2026-12-05）：缺 --arm/--spec/--list-arms 任一关键参数时退出码 1（工具自检 usage 提示，stdout 为 usage 文本），30s 步骤超时为「不触发真实重放」的时间护栏（design.md D2 用例 8 与 D3 禁触清单）。契约出处 evaluation/run_replay.py:526-558（main 自检分支）。 | pass | 0/2 | - |
| run-swebench-missing-instance-infra-code | run_swebench.py 缺 --instance 契约（实机锚定 2026-12-05）：argparse required 缺参标准 error 行为——退出码 2（README 约定 2=infra 失败档，断言锁定工具实际行为而非文档宣称的 1，tasks.md 2.2），stderr 含「the following arguments are required: --instance」，30s 超时为「不触发真实任务执行」的时间护栏（design.md D2 用例 9 与 D3 禁触清单）。契约出处 evaluation/run_swebench.py:333-336（--instance required=True）。 | pass | 0/2 | - |
| verify-yaml-regression-section-placed | verify.yaml regression 段落位且既有段一字不动：出现 regression 段（cmd 含 python3 -m pytest 与 --junit-xml、output 同路径 .fenix/regression/junit.xml、format: junit、timeout_seconds 在位），prepare 段原样保留（ast.parse 语法门在案）——仅补段不动其它顶层键（tasks.md 3.1、design.md D4）。契约出处 .fenix/verify.yaml 现状（prepare 段）与 design.md D4 落位样例。 | pass | 0/8 | - |
| gitignore-regression-and-readme-docs | 产物卫生与文档同步：.gitignore 追加 .fenix/regression/（junit.xml 运行产物防散件复发，design.md D5）；evaluation/README.md 增补「回归测试」段——如何跑（--junit-xml 一键命令）、产物路径 .fenix/regression/junit.xml、与 verify.yaml regression 契约的关联、新增用例准入标准（tasks.md 4.1）。契约出处 tasks.md 3.2 / 4.1 与 proposal.md Modified Capabilities。 | pass | 0/6 | - |
| pytest-suite-first-run-green | 套件一键执行全绿：python3 -m pytest tests/ -q 退出码 0，汇总行出现「N passed」（N≥1，拒绝空套件假绿）且不含 failed/error（design.md D6 验收口径 1；D3 单用例 ≤10s、整套 <60s 以 120s 步骤超时兜底）。契约出处 proposal.md 目标段与 design.md D6。 | pass | 0/3 | - |
| pytest-suite-rerun-stable-and-junit | 套件复跑稳定并产出 JUnit XML：第二次 pytest 全绿（design.md D6「稳定复跑两次无 flaky」）；再以 --junit-xml=.fenix/regression/junit.xml 运行，产物文件在场且 failures/errors 为 0、tests 计数非零、无 skipped（全绿口径）。契约出处 proposal.md 目标段「套件可产出 JUnit XML」与 design.md D4。 | pass | 0/8 | - |
| verify-contract-selfcheck-regression-pass | verify 契约三段自证全通且 regression 自证行成功：fenix_verify_contract.py 退出码 0，stdout 含「[prepare] ✓ 通过」「[regression] ✓ 通过」独立行与「✓ 有效」（tasks.md 3.1 硬门）。前置步骤把框架自证脚本从主树 .fenix/bin/ 复制到验证树（.fenix/* 不入库、属运行时工具复制），PYTHONPATH=/root/fenixd 供 core.* 导入（fenixd selfcheck 惯例）。契约出处 /root/fenix-sdlc-evolution/.fenix/bin/fenix_verify_contract.py:329-348 与 tasks.md 3.1。 | pass | 0/5 | - |
| workspace-hygiene-evaluation-untouched | 非目标回归点——evaluation/ 零改动卫生检查：全套件运行之后 git status --porcelain evaluation/ 输出为空（被测工具无任何改动/新增散件；__pycache__ 与运行产物均被 .gitignore 排除，porcelain 空即真零接触）。验证 proposal.md 非目标「不改动 evaluation/*.py 现有工具的任何行为/文件」。 | pass | 0/1 | - |

## 本轮场景集变更

当前稳定场景集共 15 个（第 1 轮）。

- 首轮写入 15 个场景

