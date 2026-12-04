# evaluation 回归测试套件与 regression 契约落位

## 背景

本工程（fenix-sdlc-evolution）是 fenixd 框架的消融评测基架，`evaluation/*.py` 五个工具模块已交付并通过 build-ablation-eval-harness SPEC 验证合流。但工程自身**没有任何测试体系**：根级无 package.json / pyproject.toml / go.mod / pom.xml / requirements*.txt，全树（除 `.fenix/verify-snapshot/` 下患者沙箱夹具）无 test_*.py / conftest.py / pytest.ini。

由此引发结构性死锁（详见 request.md）：code-fix 车道 D5 回归门要求 verify.yaml 存在 regression 段（缺段即 fail-closed），而 regression 段起草规约要求「无测试体系 MUST 省略、不得臆造命令」——两条规则在本项目上互斥。同根因 admin 处置已三度发生（2026-12-04 17:05 起，约 10 分钟/轮复发节奏），21 条 scheduled code-review 台账（覆盖 evaluation/*.py 与 data/path2/*.py 共 8 文件）被拦无法投递修复批。

## 问题定义

1. evaluation/*.py 工具的既有行为契约（CLI 参数、退出码约定 0/3/1/2、stdout 输出形态、容错语义）只靠 README 文字与开发轮记忆承载，无机器可执行的回归防线——任何后续改动（含 code-fix 自动修复批）都无法证明未破坏既有契约。
2. verify.yaml regression 段因「无可产出 JUnit XML 的命令」而合法缺席，code-fix 车道 D5 门因此永久 fail-closed，自动修复能力对本项目停摆，且 admin 信号空转烧预算。

## 目标

- `tests/` 下交付 pytest 回归套件，覆盖 evaluation/*.py 的公共 CLI 契约：`--validate` / `--demo` / `--list-arms` 自检模式、退出码约定（0 判定过 / 3 判定不过 / 1 基架错误 / 2 infra 失败）、关键容错语义（坏记录跳过 + stderr 警告、空 runs 目录报错）与幂等性（--demo 重复运行输出一致）。
- 套件可产出 JUnit XML：`python3 -m pytest tests/ -q --junit-xml=.fenix/regression/junit.xml`。
- 按手册将该命令落位 `.fenix/verify.yaml` regression 段（仅补段，不动 prepare/serve/ready 与其它顶层键），`python3 .fenix/bin/fenix_verify_contract.py` 自证三段全通且 regression 自证行成功。
- code-fix 车道 D5 门解除 blocked（regression_section_missing 消失），被拦的 21 条台账在下一检查点恢复派批。

## 非目标

- 不追求覆盖率指标：不为凑数给内部函数写白盒单测，只锁定公共 CLI 契约与既有文档声明的行为。
- 不跑真实重放 / SWE-bench 任务（重依赖、长耗时、消耗预算）——套件仅覆盖轻路径（自检模式、参数校验、清单输出、夹具级数据流）。
- 不改动 evaluation/*.py 现有工具的任何行为（测试只读消费其公共契约；若测试暴露真实缺陷，按框架流程另行立项/走 code-fix 台账，不在本 SPEC 内顺手修）。
- 不改动 verify.yaml 的 prepare/serve/ready 及其它顶层键。
- 不修改 fenixd 框架 D5 门语义（框架演进属另一条线，见 admin 处置记录 suggested_choice）。

## New Capabilities

- `tests/`：pytest 回归套件（conftest 夹具 + 按工具分文件的契约用例），`python3 -m pytest tests/` 一键执行，`--junit-xml=.fenix/regression/junit.xml` 产出回归报告。

## Modified Capabilities

- `.fenix/verify.yaml`：追加 regression 段（cmd + output + format: junit），使 code-fix D5 门与周期回归检查点获得真实回归防线。
- `evaluation/README.md`：增补「回归测试」段（如何跑、产物路径、与 verify 契约的关联）。
- `.gitignore`：追加 `.fenix/regression/`（junit.xml 为运行产物，防散件复发）。

## Docs Impact

```yaml
no_impact: >-
  本 SPEC 新增 tests/ 回归套件并按手册仅补 .fenix/verify.yaml 的 regression
  段，不改动 evaluation/*.py 工具行为与评测协议语义；evaluation/README.md
  增补属项目内自述文档，不在 docs/help/ 或 spec/knowledge/ 校验范围。
  docs/help/ 两页（guides/ablation-protocol.md、reference/metrics-dictionary.md）
  与 spec/knowledge/ ablation-evaluation 域各能力页描述的规则、契约与度量
  口径均不受测试套件新增影响，无需同步修订。
```
