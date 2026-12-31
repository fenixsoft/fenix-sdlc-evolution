# L2 需求卡执行器
<!-- knowledge: capability=l2-card-executor rev=1
     sources=spec/changes/add-l2-card-executor -->

把 L2 绿地需求卡变成可评 fenix 的端到端评测格：空仓库临时项目里由卡
确定性生成 SPEC 四件套，钉扎外科医生 daemon 跑到终态，产出由冻结的
隐藏 / NFR 测试判定，与裸 agent 臂同 schema 记录、两臂可直接对照。

## 规则

- 端到端执行：`l2_card_exec.py --card <id> --arm fenix` 一条命令跑通
  「建临时项目 → 生成 SPEC 四件套 → 注册并驱动 fenix → 判定」全链路，
  运行记录落 `evaluation/runs/`，命名 `<card>.fenix.<ts>.json`，字段
  命名对齐 l2b_validate 输出，必含 hidden_passed / nfr_pass / tokens /
  wallclock / rounds / 终态。
- 任务准备确定性：SPEC 四件套由卡确定性生成——卡 `spec.md` 原文入
  `specs/<capability>/spec.md`，proposal / design / tasks 由 REQ 列表
  按模板填充（tasks 按 REQ 编号分组），不引入 LLM 起草。
- 临时项目：每卡在 `evaluation/sandboxes/l2b/<card>/`（gitignored）建
  一次性空仓库，每格一次性使用。
- verify 契约：fenix daemon 在空项目上需要 verify.yaml，由执行器按卡
  card.yaml 的 family 与 REQ 类型生成最小契约。
- fenix 臂执行：临时项目注册后以钉扎外科医生 daemon 跑到 done /
  blocked，预算与超时对齐 run_replay。
- 判定独立：产出只由 l2b_validate 的隐藏测试与 NFR 测试判定
  （`status_source = l2b_validate`），不读 fenix 自述。
- 两臂可比：同一张卡的 fenix 与 bare_agent 记录字段同构（键集合
  一致），`arm` 分别为 fenix / bare_agent，可直接进聚合器。
- bare 臂路径：L2 卡的裸 agent 臂以函数级 import 复用 `run_bare.py`
  的分发核心，不走 `cmd_bare` 全流程——该入口硬性锚定患者快照语义
  （spec 注册于 snapshot_manifest、沙箱含 `.fenix/sandbox-meta.json`
  且零残留），L2 空仓库项目不满足也不应满足。
- 批量接入：`run_batch.py --layer l2b` 按卡清单生成「卡 × 两臂」分派
  cells（`{tool: l2b, card, arm}`），与 `--plan` 互斥、带 layer 时不
  要求 `--plan`；选卡优先级 `--l2b-cards` 显式 id → `--l2b-manifest`
  （默认 `data/l2b/l2b_manifest.json`，可 `--l2b-family` 过滤、
  `--l2b-limit` 截断）；臂只允许 fenix / bare_agent，格 id 形如
  `l2b.<card>.<arm>`。
- 首批评测范围：只取 tier ≤ 8 场景（low / mid 档）卡，high 档
  （>8 场景）耗时不入首批。

## 关键行为

- 冒烟口径：2 张 fixture 卡 × 2 臂共 4 条记录，报告落
  `evaluation/reports/l2b_exec_smoke/l2b_exec_smoke_report.md`。

## 代码锚点

- 主实现：`evaluation/l2_card_exec.py`
- 单源符号：`build_four_pieces`（卡→四件套确定性生成）、
  `generate_verify_contract`（最小 verify 契约）、`run_fenix_arm` /
  `run_bare_arm`（两臂执行）、`judge_workspace`（判定）、
  `_build_record`（记录构造）、`cmd_exec`（单卡执行收口）；批量分派
  为 `evaluation/run_batch.py` 的 `build_l2b_plan`
- 消费方：`evaluation/run_batch.py`（--layer l2b 分派）；判定复用
  `evaluation/l2b_validate.py`；裸 agent 分发核心复用
  `evaluation/run_bare.py`；卡清单 `data/l2b/l2b_manifest.json`
- 守卫测试：`tests/test_l2_card_exec.py`；fixture 卡
  `tests/fixtures/l2b_card_mini/`

## 溯源

- 2026-12-31 add-l2-card-executor（spec/changes/add-l2-card-executor/）：新建本页——卡到 SPEC 到判定的端到端执行链、四件套确定性生成、fenix / bare_agent 两臂同 schema、run_batch --layer l2b 批量接入与 4 格冒烟
