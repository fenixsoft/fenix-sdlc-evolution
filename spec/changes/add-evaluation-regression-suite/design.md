# Design: evaluation 回归测试套件与 regression 契约落位

## D1 测试形态裁决：黑盒 CLI 契约测试

套件形态定为**黑盒 CLI 契约测试**（subprocess 驱动 `python3 evaluation/<tool>.py ...`，断言退出码/stderr 关键词/stdout 产物），不作白盒 import 级单测。理由：

1. 被测价值在「工具作为评测基架零件的对外契约」（退出码约定是重放判定链与消融协议的跨模块协议，README.md「退出码约定」段明文在案），而非函数内部实现。
2. 黑盒形态天然抗重构：实现轮自由度不受测试内部耦合钳制，code-fix 自动修复批改内部结构不会误伤回归防线。
3. 工具已被 build-ablation-eval-harness 验证轮真机实证过（冒烟 4 格 + 最小真机探针），黑盒层面锁定既有行为即可，无需深入白盒补测。

## D2 用例清单（按工具 × 契约矩阵）

被测面以**代码与 README 现状为准**（实现轮动手前先读各工具 argparse 定义与本表核对；本表与实现冲突时以实现为准修订本表，禁止反向改工具凑测试）：

| 工具 | 用例 | 断言锚点 |
| --- | --- | --- |
| aggregate_metrics.py | 空 runs 目录 → 退出码非 0 | tasks 4.1 契约「runs 目录为空时报错退出码非 0」 |
| aggregate_metrics.py | 含坏记录的 runs 目录 → 跳过坏记录 + stderr 警告 + 正常记录仍聚合 | tasks 4.1 契约「单条记录字段缺失时跳过并 stderr 警告」（验证轮探针实证关键词：跳过/broken/警告） |
| aggregate_metrics.py | 正常夹具 runs 目录 → 产出 metrics JSON，P0 字段在位 | first_pass_rate / rework_loop_tokens / attribution_dist / breaker_rate / 周期级 counts |
| bootstrap_ci.py | --demo → 退出码 0，输出含点估计与 CI | tasks 4.2 契约 |
| bootstrap_ci.py | --demo 重复两次 → 输出逐字节一致（B=10000 种子 42 幂等） | tasks 4.2 契约「重复运行结果一致」 |
| build_sandboxes.py | --validate 沙箱全缺省态 → 退出码 1 + failures JSON 逐条报「沙箱目录不存在」（评审实测 2026-12-05：invalid=30 → rc=1；正路径 exit 0 无环境前提，不作主张，见下方评审实测注记） | tasks 2.1 契约（校验语义 = HEAD 一致 + 四件套存在 + config 可解析，build_sandboxes.py:126）；**只校验不构建** |
| run_replay.py | --list-arms → 退出码 0，输出含 6 臂名 | tasks 2.2 契约；arms/arms.yaml 唯一事实源 |
| run_replay.py | 缺 --arm/--spec/--list-arms 任一 → 退出码 1（工具自检 usage 提示，评审实测 rc=1）且**不触发真实重放** | 退出码约定；重放真实路径严禁在本套件触达（D3） |
| run_swebench.py | 缺 --instance → 退出码 2（argparse required 缺参标准 error 行为，评审实测 rc=2，README 约定 2=infra 失败档）且**不触发真实任务** | 退出码约定；SWE-bench 真实路径严禁在本套件触达（D3） |

夹具：metrics 用例的 runs 样本由用例自造（tmp 目录写最小合法/损坏 JSON），不依赖 `evaluation/runs/` 实验残留（该目录是实验产物，内容随消融矩阵推进漂移，不得作测试固定依赖）。

> 评审实测注记（2026-12-05）：`evaluation/sandboxes/` 与 `evaluation/runs/` 当前均不存在（消融实验未真跑，两目录皆被 .gitignore「evaluation 运行时产物」段排除）；build_sandboxes.py 的 SANDBOX_BASE 写死 `evaluation/sandboxes`（L55）且无 CLI 参数可注入 tmp 根，故「对现存合法沙箱 --validate → exit 0」的正路径用例无稳定环境前提，本表不作主张。若实现轮时消融沙箱已在场，可按本表「与实现冲突时以实现为准」条款补正路径用例（正路径用例亦受环境状态漂移约束，须与「不依赖实验残留」原则自洽）。

## D3 禁触清单（套件红钱）

- 不触达真实重放路径（run_replay --arm 真跑）、SWE-bench 真实执行（run_swebench --instance 真跑）、患者沙箱构建（build_sandboxes 真构建）——三者涉及 daemon 驱动、pip 装配、长时任务，属消融矩阵实验资源，回归套件不得消费。
- 不写任何需要网络的用例。
- 单用例墙钟上界 10s 量级，整套件目标 <60s（为 verify 链与周期回归保留余量）。

## D4 regression 段落位（最后一公里）

套件全绿后（同一 SPEC 内任务 3.1）按 Administrator 手册「仅补 regression 段」流程落位：

```yaml
regression:
  - cmd: python3 -m pytest tests/ -q --junit-xml=.fenix/regression/junit.xml
    output: .fenix/regression/junit.xml
    format: junit
    timeout_seconds: <实测套件耗时 × 余量，缺省 1800 可接受>
```

流程铁律：草稿并入 `.fenix/verify.yaml` 时 prepare/serve/ready 与其它顶层键一字不动；`python3 .fenix/bin/fenix_verify_contract.py` 三段自证全通且 `[regression] ✓ 通过` 独立行成功才算数；git 提交留痕。若落位时套件尚不能稳定全绿（flaky），先修 flaky 再落位——**禁止**把红套件写进 regression 契约（会让 code-fix 合回门与周期回归双双空转）。

## D5 产物卫生

`.fenix/regression/`（junit.xml 运行产物）写入 `.gitignore`——junit.xml 每轮回归重写，入库必致 stray WIP 复发（框架已有生成物散件三度处置实证）。tests/ 源码正常入库。

## D6 验收口径

1. `python3 -m pytest tests/ -q` 全绿（稳定复跑两次无 flaky）。
2. verify.yaml 自证：三段全通 + regression 独立行成功。
3. code-fix 车道下一检查点不再出现 regression_section_missing blocked（regression 段在场即放行，D5 门判据为段存在性 + 自证）。
4. 台账消化不设为本 SPEC 验收项（属车道恢复后的自然续做，避免验收耦合外部调度节奏）。
