# L2 绿地需求卡
<!-- knowledge: capability=l2-cards rev=1
     sources=spec/changes/author-l2-greenfield-requirement-cards -->

评测集的自建任务源：30 张人工出题的绿地需求卡，每张含实现无关规格、
隐藏测试与参考实现；评测时 agent 只见 spec.md，从零实现后以隐藏测试判定。

## 规则

- 卡目录 `data/l2b/cards/<family>-<nn>/`，共 30 卡，6 族
  （web / api / cli / lib / migration / cross）× 5；每族按预期验证场景数
  分三档：low（≤3）/ mid（4–8）/ high（>8）。
- 每卡固定六件：`spec.md`（实现无关规格，需求以 REQ-ID 编号）、
  `hidden_tests.py`（隐藏功能测试）、`nfr_tests.py`（NFR 黑盒测试）、
  `reference.tar`（参考实现单文件打包）、`card.yaml`（元数据与
  ISO 5055 基线）、`reference_spec.md`（金标对照）；migration / cross
  族卡另含可选第 7 件 `seed/`（遗留输入资产），仅这两族需要。
- `card.yaml` 必含 family / tier / req_ids / NFR 阈值 / ISO 5055 基线；
  ISO 5055 四象（security / reliability / performance_efficiency /
  maintainability）随卡登记，性能预算口径为相对参考实现
  （relative-to-reference）。
- 隐藏测试与 NFR 测试必须在参考实现上全部通过：`l2b_validate.py` 对每卡
  判定 `hidden_all_pass` 与 `nfr_all_pass`，任一不过该卡标 invalid。
- 每个 REQ-ID 至少被一条隐藏测试覆盖，覆盖关系以测试文件内注释
  `# covers: REQ-x` 标注；缺覆盖默认只上报 uncovered 列表，
  `validate --coverage` 时升级为卡级判定门。
- NFR 阈值相对参考实现取值（如可维护性异味密度 ≤ 1.5× 参考值、安全违规
  上限 0、工作负载耗时 ≤ 参考值的固定倍数），不取绝对值。
- `nfr_tests.py` 的静态度量与安全规则只用 Python 标准库
  （ast / re / time / subprocess）自实现，不引入 radon / bandit 等
  第三方依赖。
- 盲解验证为可选开关（`--blind-solve`，默认关闭），依赖
  `add-bare-agent-control-arm` 的 `bare_agent` 臂就绪后启用；臂未就绪时
  validate 跳过盲解并在报告记 `blind_solve: skipped`，不阻塞 30 卡
  主交付，臂就绪后报告须记录每卡是否盲解通过。

## 关键行为

- validate 单卡流程：解包 `reference.tar` 到工作区 → 在参考实现上跑
  隐藏测试与 NFR 测试 → 覆盖对账 →（可选）盲解 → 汇总卡级判定。
- 盲解：空工作区起步；带 seed 的卡先把 `seed/` 遗留资产解入工作区，
  再经 `--blind-cmd` 模板派裸 agent 从 spec.md 实现，对该实现跑隐藏
  测试；agent 派发失败记 fail。
- `--emit-manifest` 生成 `data/l2b/l2b_manifest.json`：登记全部卡与
  tier 定义，migration / cross 族逐卡登记 seed 有无。

## 代码锚点

- 主实现：`evaluation/l2b_validate.py`（validate、盲解、manifest 生成）
- 单源符号：无独立单源符号（卡内容由 `data/l2b/cards/<family>-<nn>/`
  数据资产承载）
- 消费方：`data/l2b/l2b_manifest.json`；评测集波次 2 以 30 卡为绿地
  任务源
- 守卫测试：`tests/test_l2b_validate.py`（validate 通过、hidden 失败
  退出码、覆盖缺口上报与判定门、manifest 计数）

## 溯源

- 2026-12-31 author-l2-greenfield-requirement-cards（spec/changes/author-l2-greenfield-requirement-cards/）：新建本页——30 卡 6 族三档结构、六件套与 seed 可选件、参考实现全绿门槛、REQ 覆盖判定门、NFR 相对阈值与标准库约束、盲解开关
