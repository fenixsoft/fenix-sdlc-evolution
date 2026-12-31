# L2 需求卡执行器冒烟报告（l2b_exec_smoke）

> SPEC：`add-l2-card-executor` · 日期：2026-12-31 · 协议：`docs/help/guides/ablation-protocol.md` §4.9
> 定位：L2 需求卡端到端执行器（卡 → SPEC 四件套 → fenix / bare_agent 两臂实现 → l2b_validate 隐藏/NFR 判定）的机制冒烟（2 张 fixture 卡 × 2 臂 = 4 格），非完整矩阵结论。

## 1. 冒烟结果总览

**4/4 格 verdict=pass**，判定全部来自 l2b_validate（隐藏测试 + NFR 测试，`status_source=l2b_validate`），不读实现侧自述。

| 格（卡 × 臂） | verdict | 隐藏测试 | NFR | daemon/agent 终态 | rounds | tokens.in | tokens.out | wallclock |
|---|---|---|---|---|---|---|---|---|
| l2b_card_mini × fenix | **pass** | 1/1 | 过 | done | 1 | 1649520 | 34692 | 323.2s |
| l2b_card_mini × bare_agent | **pass** | 1/1 | 过 | — | 1 | 208424 | 1930 | 29.2s |
| l2b_card_mini_b × fenix | **pass** | 1/1 | 过 | done | 1 | 1293458 | 17966 | 213.0s |
| l2b_card_mini_b × bare_agent | **pass** | 1/1 | 过 | — | 1 | 180680 | 1997 | 25.9s |

## 2. 判定独立性与盲性

- 两臂 verdict 唯一来源是 l2b_validate 判定语义的产物侧执行：隐藏测试 `SUMMARY failed=0` 且退出码 0，NFR 末行 JSON 可解析且退出码 0（阈值相对 `reference.tar` 参考基线，`L2B_NFR_BASELINE` 握手）。
- 隐藏测试与 NFR 测试在实现收口之后才注入被测工作区，实现侧（fenix daemon / 裸 agent）工作期间不可见。
- 运行记录键集合两臂一致（`tests/test_l2_card_exec.py` 契约锁定），`hidden_passed` / `nfr_pass` / `tokens` / `wallclock` / `rounds` / 终态可直接进聚合器。

## 3. 基架过程记录

- 批次：`run_batch.py --layer l2b --l2b-cards l2b_card_mini,l2b_card_mini_b --l2b-name l2b_exec_smoke --parallel 2`（遵 bare_agent_smoke 报告的并发卫生：并发 ≤2 避 429）。
- 首轮批次暴露两处基架缺陷并当轮修复（均有提交）：①同卡两臂共用临时项目目录，并行派发下一臂的重建 rmtree 掉在跑 fenix daemon 的 cwd（一格 rc=1、一格 rc=2）→ 临时项目改为按臂隔离的扁平目录 `sandboxes/l2b/<卡>.<臂>/`（扁平命名同时保证钉扎 surgeon 临时 worktree 名逐卡逐臂唯一）；②执行器缺收口清理，每格泄漏一个 surgeon worktree 与主仓注册（实证 4 个）→ fenix 臂收口统一回收。
- 首轮批次的批末一格系批次外壳（后台任务时限）SIGTERM 连带终止（rc=-15），非格子自身失败；第二轮全批干净重跑，4/4 rc=0，本报告读数取自第二轮。
- fixture 卡（`tests/fixtures/l2b_card_mini{,_b}/`）为极小绿地卡（lib 族、单 REQ），六件齐全且经 `l2b_validate.py` 双 valid，专供执行器冒烟与契约测试。

## 4. 已知局限（诚实声明）

1. 格数 4 且全部为 fixture 极小卡，不构成对真实 30 卡池的矩阵结论；fenix 臂在空仓库起步（无患者代码、无知识页），测量的是绿地任务族。
2. fixture 卡单 REQ、隐藏测试 1 条，区分度低；执行器价值在链路打通与两臂同 schema 记录，不在效应量。
3. fenix 臂 wallclock/rounds 与 bare 臂语义不同（daemon 多车道轮次 vs 单次非交互会话），跨臂对照轴是 verdict / tokens / wallclock。

## 5. 结论与后续

- 机制冒烟达标：临时项目构建、四件套确定性生成、最小验证契约、钉扎外科医生装配、ready 注册、daemon 驱动至终态、l2b_validate 判定、两臂同 schema 记录、批量 `--layer l2b` 分派全链路在真实格上端到端验证通过。
- 后续：真实 30 卡池矩阵与聚合器接入属集成阶段范畴；卡 tier > 8 的耗时预算另议（design Risks）。
