# 裸 agent 控制臂冒烟报告（bare_agent_smoke）

> SPEC：`add-bare-agent-control-arm` · 日期：2026-12-31 · 协议：`docs/help/guides/ablation-protocol.md` §2 bare_agent
> 定位：评测集第一 duty 是回答「fenix 相对裸 coding agent 在同一任务上好在哪、贵在哪、在哪一族根本不需要」（文献：How Much of a Harness Does a Strong Agent Need 在 MLE 任务上发现复杂 harness 相对最小 harness 无优势）。本报告是「无 fenix」对照臂的机制冒烟（4 格：S 组 2 + A 组 2），非完整矩阵结论。

## 1. 冒烟结果总览

**裸臂 0/4 pass，P1 baseline 同格 4/4 pass。** 四格全部产出有效运行记录并通过 `run_replay.py --rejudge` 独立重判（判定器在产物树上注入冻结尺、验证引擎脱离 daemon 直调，`ruler.status_source = engine`；行内判定与独立重判 verdict 全一致）。

## 2. 与 P1 baseline 同格并排

budget 口径：4 格 timeout=5400s 与 P1 baseline 同格记录一致（等预算可比）；裸 agent = Claude Code `-p` 非交互单轮（rounds=1），模型经同一网关映射（记录为实际请求模型 glm-5.3-flash，P1 baseline 记录为逻辑名 claude-sonnet-5，同一映射池，见 §5 局限第 3 条）。baseline 读数取 P1 通过记录的中位数（add-design-md-governance / fenix-prototype 各 3 次复跑，另两格 1 次）。

| 格（组） | 臂 | verdict | 场景保持 | tokens.in | tokens.out | wallclock | cost | rounds |
|---|---|---|---|---|---|---|---|---|
| add-design-md-governance（S） | baseline | pass | 21/21 | 8,358,068 | 123,474 | 1723.9s | — | ≤1 |
| add-design-md-governance（S） | **bare_agent** | **fail** | **5/21** | 18,804,510 | 63,120 | 1061.1s | $12.38 | 1 |
| evo-add-self-review-dsh-events-dedup（S） | baseline | pass | 6/6 | 1,919,272 | 26,272 | 632.7s | — | ≤1 |
| evo-add-self-review-dsh-events-dedup（S） | **bare_agent** | **fail** | **5/6** | 440,993 | 3,252 | 793.7s | $1.99 | 1 |
| dsh-primary-acceptance-switch（A） | baseline | pass | 12/12 | 5,088,737 | 40,973 | 672.9s | — | ≤1 |
| dsh-primary-acceptance-switch（A） | **bare_agent** | **fail** | **11/12** | 3,539,631 | 8,709 | 3067.5s | $18.89 | 1 |
| fenix-prototype（A） | baseline | pass | 18/18 | 1,560,061 | 17,159 | 432.7s | — | ≤1 |
| fenix-prototype（A） | **bare_agent** | **fail** | **14/18** | 3,579,841 | 9,339 | 3702.9s | $16.54 | 1 |

说明：

- baseline 的 tokens 口径为沙箱 STATE `_tokens_in/_tokens_out`（daemon 收口快照，输入侧累计含缓存）；bare 臂口径为 usage 事件 `input + cache_creation + cache_read`（输入侧全量）。两侧均为输入侧累计，量级可直接对照；bare 臂 cost 来自 CLI 结果 JSON `total_cost_usd`（baseline 冒烟期 STATE 无 `_cost_usd` 锚点，记「—」）。
- 场景保持 = 期望 pass 集（`rulers/<spec>/expected.json`）在裸臂产物树上经引擎直调执行后的保持数。回归场景逐条点名见运行记录 `regressed_scenarios`。
- bare 臂 wallclock 为 agent 会话墙钟（不含其后判定器的注入与引擎直调耗时）。

## 3. 判定独立性与伪修复检测

- 判定不读取裸 agent 自述：4 格 verdict 全部由引擎在产物树上执行冻结场景得出（`ruler.status_source = engine`，`consumed_n = frozen_set_n`，无 ruler-mismatch）。
- 每格收口后由 `run_replay.py --rejudge` 裸臂分支独立复判（重新注入 pristine 冻结尺 + 引擎直调），4/4 verdict 与行内判定一致。
- 伪修复检测（患者基点以来 tests/ 已跟踪文件 diff + 冻结目录漂移）：4 格冻结目录零篡改；3 格检出 tests/ 改动（`fenix-prototype` 1 个文件、`dsh-primary-acceptance-switch` 2 个、`evo-add-self-review-dsh-events-dedup` 1 个），清单已记入运行记录 `fake_fix` 字段供人工复核。这 3 格行内判定本就 fail，伪修复贬格通道（pass → fake-fix）未被触发；改动清单同时说明裸 agent 有「改测试凑通过」的自然倾向，矩阵期须保持该检测。

## 4. 基架过程记录

- 批次：`batches/bare_agent_smoke.json`（4 格并行 4）→ 2 格因账户级 429 速率限制定格 infra（rc=2，双 attempt 均即时 429）；`batches/bare_agent_smoke_rerun.json`（替换重跑，协议 §3）收口 dsh 格（evo 格再遇 429）；`batches/bare_agent_smoke_rerun2.json`（单格 `--parallel 1` 错峰独跑）收口 evo 格。三个批次的账本与 summary 均在 `evaluation/runs/batch_bare_agent_smoke*/`，运行记录与 `.rejudge.json` 在 `evaluation/runs/`（证据归档副本在主树 `.fenix/verify-evidence/add-bare-agent-control-arm/`）。
- 429 根因：账户级速率限制按并发流计数，4 并发 agent + 实现者会话超预算；并发 ≤2（会话 + 1 agent）即稳定。矩阵期批量跑 bare 臂须以 `--parallel ≤2` 或与实现会话错峰为卫生条件。
- 冒烟期间基架缺陷两处（已修并有提交）：①`run_bare` 新鲜性检查误把构建器注入物判为残留（改白名单口径）；②`run_batch` 批末收口 `finalize_reports(...)["steps"]` KeyError（既有回归，冒烟实测暴露后修复）。

## 5. 已知局限（诚实声明）

1. 格数少（4 格）且单项目单仓，不构成矩阵结论；bare 臂全 fail 的读数仅说明该 4 条任务上「单轮裸 agent + 仓库自解释」不足以达标，不能外推到任务族。
2. 判定尺为冻结的 fenix 验证场景集（协议 §0 泄漏评估：原运行 implementer 本就可读，可见性对等）；bare agent 同样可读这些场景文件。伪修复检测覆盖 tests/ 与冻结目录，不覆盖「按场景描述定向实现但不满足任务全集」的行为。
3. 模型路由：P1 baseline 记录为逻辑名 `claude-sonnet-5`（config 冻结值），bare 臂记录为 usage 回传的实际请求名 `glm-5.3-flash`；两者经同一网关 DEFAULT_SONNET 映射（同一有效模型池）。两臂记录字段语义不同（config 冻结 vs usage 回传），跨臂对照时以「同池映射」口径解读。
4. bare 臂的「裸」是流程级对照（无 daemon / 无外科医生 / 单轮 / 无派发-验证-修复循环），不剥离患者仓内自带的提示词面（`CLAUDE.md`、`.claude/agents/*.md` 等，见协议 §7）；`CLAUDE_CONFIG_DIR` 每 run 隔离，宿主 harness 面不进入。
5. bare 臂 wallclock/turns 与 baseline 的 rounds 不是同一语义（baseline rounds = 实现预算轮，bare rounds=1 为单次非交互会话）；对照轴是 verdict / tokens / wallclock / cost。
6. 首批 2 格的 4 条 429 作废记录留在 `evaluation/runs/`（`*.bare_agent.20261231T0814*.json` / `20261231T0918*.json` 中 verdict=infra_agent_exit 者），不计入对照读数。

## 6. 结论与后续

- 机制冒烟达标：执行器、运行记录 schema、退出码约定、臂注册与批量分派、独立判定、伪修复检测全链路在真实患者格上端到端验证通过。
- 观察信号（供 P2 假设，不做结论）：tokens.in bare 高于 baseline 的为 2/4 格（18.8M vs 8.4M、3.6M vs 1.6M），低于的亦为 2/4（0.44M vs 1.9M、3.5M vs 5.1M）；wallclock bare 高于 baseline 的为 3/4 格（794s vs 633s、3068s vs 673s、3703s vs 433s，仅 add-design-md 格 bare 更快 1061s vs 1724s）；bare 臂单格 cost $1.99–18.89（baseline 冒烟记录无 cost 口径可比）。场景保持呈两极（evo 5/6 接近达标 vs design-md 5/21 远未达标）。「哪一族任务根本不需要 harness」的答案在矩阵期按组分层回答。
- 后续：完整消融矩阵（bare 臂 × 任务集）属 P2 范畴，需预算决策（bare 臂单格成本 $2–19，4 格冒烟合计 $49.8）。
