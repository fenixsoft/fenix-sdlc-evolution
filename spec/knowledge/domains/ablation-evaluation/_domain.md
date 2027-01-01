# 消融评测
> 最后更新：2027-01-01 19:30 UTC+8

把「fenixd 某机制是否真的有用」变成可复现测量的实验基架域：历史任务冻结为
患者沙箱，消融臂对外科医生施加机制开关，裸 agent 控制臂提供「无 fenix」
对照，重放/执行器产出带臂标签的运行记录（另 fail-open 同步落 MLflow 本地
运行库供跨批次比较），
聚合器与统计工具给出 P0 与 v3 三层口径（结果/产品/诊断 + 护栏）指标及显著
性判定；任务源分外部尺（SWE-bench）、自建卡（L2 绿地需求卡）与自动派生
（L2 特性任务反推）三路，绿地卡经 L2 执行器在空仓库确定性生成 SPEC
四件套、以隐藏/NFR 冻结测试跑成 fenix × 裸 agent 两臂对照，另有归档/
L2-A 自动摄入管线把历史 SPEC 与派生清单折叠为 L1 候选供人审入集；金标
对照两臂以裸 implementer 量交接物有效性赤字；L3 扰动注入 gym 以四层扰动
与代码变异面判定恢复 / 误修 / 伪修复 / 伪造 / 证据有效性，L3 上下文扰动层
再以五类上下文缺陷 clean/injected 两臂配对验证 handoff 与 token 代理；
L4 私有金丝雀
季度轮换配发布门三路输入 fail-closed，给候选 harness 发布把关；季度
腐化审计守住评测卡池健康，喂退役标记进任务摄入；AX 交接质量量表以六
车道 × CAFE 四维异族 judge 周期抽样审计交接上下文质量（Security 门 +
κ 校准）；集成运行器一条命令把三层 × 两臂串成一次评估，
预算护栏与层失败隔离下经 v3 聚合、静态报告与运行库写入收口；meta-eval
P0 批次再以 5 坏变体 + 2 无关改动臂在 P1 baseline 分层 20 格上检验尺子
自身的灵敏度与特异性（预注册先于运行、臂生效性探针、报告如实呈现）；
机器人维护者再把自进化候选的接受裁决收进同一闭环：草稿物化为补丁臂跑
dev 子集配对评测，PACE 序贯接受门（护栏一票否决 + e-process 假提交
受控 + 其余维度非劣）三值裁决 accept / reject / hold，经 fenix 既有
接口零核心耦合、dry-run 缺省。
完整消融矩阵属后续 SPEC。

## 能力页

| 能力页 | 简介 | 更新时间 |
| --- | --- | --- |
| [患者沙箱构建](patient-sandbox.md) | 按 snapshot_manifest 锚点把 fenixd 历史合并父提交冻结为可重放的隔离患者环境 | 2026-12-04 22:52 |
| [重放调度与消融臂](replay-scheduling.md) | 患者沙箱 × 消融臂组合成单格实验，驱动 daemon 并产出带臂标签的运行记录 | 2026-12-04 22:52 |
| [SWE-bench 任务执行](swebench-executor.md) | 以 SWE-bench Verified 官方判定语义作为外部尺驱动 fenix-new 流程 | 2026-12-04 22:52 |
| [P0 度量聚合](metrics-aggregation.md) | 把运行记录聚合为 SPEC 级/周期级 P0 指标与预算对齐双口径 | 2026-12-04 22:52 |
| [bootstrap 统计推断](bootstrap-statistics.md) | 配对 bootstrap 置信区间与消融显著性预注册判定规则 | 2026-12-04 22:52 |
| [消融实验协议](ablation-protocol.md) | 尺子原则、卫生条件、失败语义与分期的横切纪律 | 2026-12-04 22:52 |
| [评测工具回归防线](regression-suite.md) | tests/ 黑盒 CLI 契约套件锁定 evaluation 五工具对外契约，产出 JUnit 供 verify regression 段与 code-fix D5 门消费 | 2026-12-05 01:57 |
| [评测静态观测报告](eval-observability-report.md) | 批末把 metrics 与 runs 渲染为纯静态 HTML 报告与跨批索引，缺口显「—」 | 2026-12-31 16:57 |
| [L2 绿地需求卡](l2-cards.md) | 30 张自建绿地需求卡任务源：实现无关规格 + 隐藏测试 + 参考实现，validate 全绿与 REQ 覆盖双门槛 | 2026-12-31 17:02 |
| [度量 v3 结果产品层指标](metrics-v3.md) | 结果层/交接代理/护栏/诊断层的 v3 口径计算与归档回填，缺口输出 null 禁 0 伪装 | 2026-12-31 18:41 |
| [参考 SPEC 金标对照实验](reference-spec-gold.md) | L2 卡上 fenix 交接物 × 金标 reference_spec.md 两臂裸 implementer 对照，差值即交接物有效性赤字，缺口卡跳过标 null | 2026-12-31 17:46 |
| [扰动注入 gym 与恢复判定](fault-gym.md) | 四层 17 类扰动 × 代码变异面注入患者，五类机械判定恢复/误修/伪修复/伪造/证据有效性，未触发不计分母 | 2026-12-31 17:51 |
| [L2 特性任务自动派生](l2-derivation.md) | FeatureBench 式单测反向切片从带测试开源仓库自动派生跨 commit 特性任务包，三端验证自洽入册，测试原样抽取不存源码 | 2026-12-31 18:03 |
| [诊断层聚合与阶段成本归因](diagnostics-aggregation.md) | 阶段 token 归因、harness_tax 组件拆分、门命中率、flaky 与噪声底线、oracle 强度分布六键，只解释不裁决，缺口 null 禁 0 伪装 | 2026-12-31 18:24 |
| [自主级别派生指标](autonomy-level.md) | 评测器只读派生每 SPEC 自主级别：触点四类判 A0–A2、L3 与接受门证据序贯升 A3/A4，缺证据显「—」不升级 | 2026-12-31 18:41 |
| [裸 agent 控制臂](bare-agent-arm.md) | 「无 fenix」对照臂：患者沙箱内裸 agent 只拿 SPEC 四件套同预算单轮执行，冻结尺独立判定，同 schema 记录 | 2026-12-31 18:49 |
| [月度回放回归检测](monthly-replay.md) | 按月种子从 Path 2 池分层抽 10 格 baseline 回放对照冻结期望，回归列 alert.json 六键契约，批次自动进跨批索引 | 2026-12-31 19:09 |
| [评测任务自动摄入](task-ingestion.md) | 归档与 L2-A manifest 双源幂等折叠为 L1 候选全量清单，era_flags 时代风险 + 审计退役标记，入集走人工审阅 | 2026-12-31 19:55 |
| [金丝雀集与发布门](canary-release-gate.md) | L4 私有金丝雀三源分层抽样季度轮换 1/3 与 ID/哈希防火墙，发布门三路输入 fail-closed 噪声带判定，报告落 reports/gate 不入共享 runs | 2026-12-31 20:06 |
| [基准腐化审计节律](benchmark-audit.md) | 季度四类机械检查（镜像可构建 / 隐藏测试绿 / 尺子有效 / 抽样盲解复验）出卡池健康报告，10% 阈值告警，health.json 喂 ingest 退役标记 | 2026-12-31 20:15 |
| [评测运行库接入](eval-tracking-store.md) | 运行记录 fail-open 同步写入 MLflow 本地 sqlite 运行库：params=行为元组、metrics=全指标展平点路径键，run_id tag 幂等，并发写串行化 | 2026-12-31 20:24 |
| [L2 需求卡执行器](l2-card-executor.md) | 空仓库里由卡确定性生成 SPEC 四件套、钉扎 fenix 跑到终态、隐藏/NFR 测试判定，fenix 与裸 agent 两臂同 schema 可比 | 2026-12-31 20:58 |
| [上下文扰动层](context-disturbance.md) | 五类上下文缺陷注入患者上下文面，clean/injected 同格两臂配对按预注册方向验证 handoff 与 token 代理，结论「仅 B+token 口径」 | 2026-12-31 21:07 |
| [评测集集成运行器](evaluation-integration-runner.md) | 一条命令串起 L1/L2/L3 × 两臂经 v3 聚合与报告链收口，预算硬护栏、层失败隔离、依赖缺席降级不造桩 | 2026-12-31 22:43 |
| [AX 交接质量量表审计](ax-audit.md) | 六车道 × CAFE 四维异族 LLM judge 周期抽样审计交接上下文质量：Security 门不计分、锚定集 κ 校准、人工分缺席 null 口径 | 2026-12-31 23:00 |
| [评测集灵敏度特异性检验](meta-eval-batch.md) | 5 坏变体 + 2 无关改动臂在 P1 baseline 分层 20 格检验尺子自身：预注册先于运行、臂生效性探针、配对 bootstrap 报告契约 | 2027-01-01 09:05 |
| [meta-eval 产物卫生校验](meta-eval-hygiene-fix.md) | preregister 每臂带 min_effect、探针记录布尔或原因二选一、报告逐格不截断且 P1 格名 ≥20，冻结检查机械判据 + pytest 回归门 | 2027-01-01 09:09 |
| [序贯接受规则与机器人维护者](pace-robot-maintainer.md) | 轮询 fenix pending 候选物化补丁臂跑 dev 子集配对评测，PACE e-process 序贯门 + 非劣 + 护栏一票否决出 accept/reject/hold，dry-run 缺省零核心耦合 | 2027-01-01 09:49 |
| [裸臂基线残留盘点](bare-arm-residue-fix.md) | untracked 盘点 `-uall` 逐文件列举 + 白名单前缀递归放行：整目录未跟踪不误判，越界文件仍拒绝运行 | 2027-01-01 11:25 |
| [裸臂沙箱环境自洽](bare-arm-sandbox-env.md) | 子进程 env 显式注入 IS_SANDBOX=1 不依赖父环境继承，父值一律覆盖为 1，任意 shell 启动裸臂均可运行 | 2027-01-01 13:13 |
| [L2 NFR 扫描排除口径](l2-nfr-scan-scope.md) | 判定子进程统一注入 L2B_NFR_EXCLUDE_DIRS 排除 .fenix/.claude/node_modules/.git 并摘悬空软链，排除集与摘链单源共享、两臂同口径 | 2027-01-01 19:30 |
