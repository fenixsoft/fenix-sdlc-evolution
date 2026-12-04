# Tasks: add-evaluation-regression-suite — evaluation 回归测试套件与 regression 契约落位

## Deliverables

```yaml
- path: tests/conftest.py
  kind: new
- path: tests/test_aggregate_metrics.py
  kind: new
- path: tests/test_bootstrap_ci.py
  kind: new
- path: tests/test_build_sandboxes.py
  kind: new
- path: tests/test_run_replay.py
  kind: new
- path: tests/test_run_swebench.py
  kind: new
- path: .fenix/verify.yaml
  kind: modify
- path: .gitignore
  kind: modify
- path: evaluation/README.md
  kind: modify
```

## 1. pytest 基建与度量工具契约用例

- [x] 1.1 建 `tests/` 套件骨架：`conftest.py` 提供项目根定位夹具与 tmp 隔离目录夹具（subprocess 以项目根为 cwd，`PYTHONPATH`/环境继承策略注明）；编写 `tests/test_aggregate_metrics.py` 黑盒 CLI 契约用例——空 runs 目录退出码非 0；含坏记录 runs 目录跳过坏记录 + stderr 警告关键词命中 + 正常记录仍聚合；正常夹具 runs 目录产出 metrics JSON 且 P0 字段在位（first_pass_rate / rework_loop_tokens / attribution_dist / breaker_rate / 周期级 counts）。夹具 runs 样本由用例自造（tmp 内最小合法/损坏 JSON），不得依赖 `evaluation/runs/` 实验残留。单用例墙钟 ≤10s。
- [x] 1.2 编写 `tests/test_bootstrap_ci.py`：--demo 退出码 0 且输出含点估计与 CI；--demo 重复两次 stdout 逐字节一致（B=10000 种子 42 幂等契约）。

## 2. 沙箱 / 重放 / SWE-bench 工具轻路径用例

- [x] 2.1 编写 `tests/test_build_sandboxes.py`：--validate 对沙箱全缺省态（`evaluation/sandboxes/` 不存在——SANDBOX_BASE 写死 `evaluation/sandboxes`、无参数可注入 tmp 根，评审实测 invalid=30 逐条报「沙箱目录不存在」）断言退出码 1 且 failures JSON 逐条含该报错——锁定校验器缺省态报错契约（**只校验不构建**，禁触真实构建；正路径 exit 0 依赖消融实验真跑产生的沙箱、无稳定环境前提，不作主张）；编写 `tests/test_run_replay.py`：--list-arms 退出码 0 且输出含 arms.yaml 的 6 臂名；缺 --arm/--spec 关键参数时退出码 1（评审实测 rc=1 成立）且不触发真实重放。
- [x] 2.2 编写 `tests/test_run_swebench.py`：缺 --instance 等关键参数时退出码 2（argparse required 缺参标准 error 行为，评审实测 rc=2；README 退出码约定 2=infra 失败档——断言锁定工具实际行为而非文档宣称的 1）且不触发真实任务执行（argparse/入参契约层，禁触真实 SWE-bench 路径）。全套件 `python3 -m pytest tests/ -q` 稳定全绿（复跑两次无 flaky）且总墙钟 <60s。

## 3. regression 契约落位与车道解阻

- [x] 3.1 按 Administrator 手册「仅补 regression 段」流程把 `python3 -m pytest tests/ -q --junit-xml=.fenix/regression/junit.xml` 落位 `.fenix/verify.yaml` regression 段（cmd + output 同路径 + format: junit + timeout_seconds 按实测耗时设值；**prepare/serve/ready 与其它顶层键一字不动**）；`python3 .fenix/bin/fenix_verify_contract.py` 三段自证全通且 `[regression] ✓ 通过` 独立行成功后随本 SPEC 合回。若套件存在 flaky，先修 flaky 再落位，禁止红套件入契约。
- [x] 3.2 `.gitignore` 追加 `.fenix/regression/`（junit.xml 运行产物防散件复发）；确认 code-fix 车道下一检查点不再出现 regression_section_missing blocked（regression 段在场、自证通过即放行）。

## 4. 文档同步

- [x] 4.1 `evaluation/README.md` 增补「回归测试」段：如何跑 tests/（含 junit-xml 一键命令）、产物路径 `.fenix/regression/junit.xml`、与 verify.yaml regression 契约及 code-fix 车道的关系、新增用例的准入标准（黑盒 CLI 契约、单用例 ≤10s、禁触 D3 真实路径清单）。
