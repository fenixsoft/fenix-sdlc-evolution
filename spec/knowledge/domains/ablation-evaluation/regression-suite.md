# 评测工具回归防线
<!-- knowledge: capability=regression-suite rev=1
     sources=spec/changes/add-evaluation-regression-suite -->

tests/ 下的 pytest 黑盒套件锁定 evaluation/*.py 五个工具的公共 CLI 契约，
是消融评测基架唯一的机器可执行回归防线，也是 verify 契约 regression 段与
code-fix 车道 D5 回归门的命令来源。

## 规则

- 套件形态为黑盒 CLI 契约测试：subprocess 驱动
  `python3 evaluation/<tool>.py ...`，断言退出码 / stderr 关键词 / stdout
  产物；不做白盒 import 级单测，不为凑覆盖率指标给内部函数写测试。
- 锁定的契约面：自检模式（`--validate` / `--demo` / `--list-arms`）、
  退出码约定（0 判定过 / 3 判定不过 / 1 基架错误 / 2 infra 失败，与重放
  调度、SWE-bench 执行器两页口径一致）、容错语义（坏记录跳过 + stderr
  警告、空 runs 目录报错非 0）、幂等性（bootstrap `--demo` 重复运行输出
  逐字节一致，B=10000 种子 42）。
- 禁触清单：真实重放（run_replay `--arm` 真跑）、SWE-bench 真实执行
  （run_swebench `--instance` 真跑）、患者沙箱真构建（build_sandboxes 真构
  建）一律不得触达——三者属消融矩阵实验资源；不写需要网络的用例；单用例
  墙钟 10s 量级，整套件目标 <60s。
- 夹具纪律：metrics 用例的 runs 样本由用例在 tmp 目录自造（最小合法 /
  损坏 JSON），不依赖 `evaluation/runs/` 实验残留——该目录内容随消融矩阵
  推进漂移，不得作测试固定依赖。
- 被测面基准：以代码与 README 现状为准；测试与实现冲突时以实现为准修订
  测试，禁止反向改工具凑测试。测试暴露的真实缺陷按框架流程另行立项或走
  code-fix 台账，不在套件内顺手修。

## 关键行为

- 执行入口 `python3 -m pytest tests/ -q`；回归报告以
  `--junit-xml=.fenix/regression/junit.xml` 一键产出。
- verify 契约 regression 段承载该套件（cmd 即上述 pytest 命令，output
  `.fenix/regression/junit.xml`，format junit）；code-fix 车道 D5 门以
  「段存在性 + 自证通过」放行。
- 只有稳定全绿的套件才可写入 regression 契约：flaky 先修再落位，红套件
  入契约会令 code-fix 合回门与周期回归双双空转。
- `.fenix/regression/` 产物目录不入库（junit.xml 为每轮重写的运行产物，
  列入 .gitignore）；tests/ 源码正常入库。

## 代码锚点

- 主实现：`tests/`（conftest.py 夹具 + 按工具分文件的契约用例）
- 单源符号：五个契约用例模块与 evaluation/ 五工具一一对应——
  tests/test_aggregate_metrics.py、tests/test_bootstrap_ci.py、
  tests/test_build_sandboxes.py、tests/test_run_replay.py、
  tests/test_run_swebench.py
- 消费方：`.fenix/verify.yaml` regression 段（cmd / output / format）、
  `evaluation/README.md` 回归测试段
- 守卫测试：`python3 .fenix/bin/fenix_verify_contract.py` 三段自证含
  `[regression]` 独立行；套件两遍复跑无 flaky 为稳定口径

## 溯源

- 2026-12-05 add-evaluation-regression-suite（spec/changes/add-evaluation-regression-suite/） — 新建：黑盒 CLI 契约回归套件、禁触清单与夹具纪律、verify regression 段落位与产物卫生约定
