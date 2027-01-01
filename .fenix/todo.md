## 2026-12-04

- 自上次自省以来无 SPEC 活动，跳过自省。
### 知识真相源
- audit 待人工发现：spec/knowledge/domains/ablation-evaluation/swebench-executor.md：锚点悬空: F2P/P2P
- audit 待人工发现：spec/knowledge/domains/ablation-evaluation/replay-scheduling.md：锚点悬空: 3/4
- audit 待人工发现：spec/knowledge/domains/ablation-evaluation/patient-sandbox.md：锚点悬空: 1/2

## 2026-12-05

### 浪费
- **单个 implementer run 成本时长轮数三重离群且成功收尾**
  - 自进化：问题部分成立 / 建议部分合理 / — 不需要
  - 影响：窗口内最大单件消耗：run impl-build-ablation-eval-harness-1796374292-a1（消融基架 SPEC 的一轮 implementer 实现 run）cost_usd=12.13（同车道组中位 2.01 的 6.0 倍）、duration 4199 秒（组中位 441 秒的 9.5 倍）、turns=181（组中位 58.5 的 3.1 倍）；成功收尾，无失败返工，但单件消耗显著高于同侪。
  - 证据：数据摘要初筛离群行 + 本人回源 run 档案 .fenix/runs/archive/impl-build-ablation-eval-harness-1796374292-a1.jsonl 的 run_metrics 行：input_tokens=229410、cache_read_input_tokens=16860096、tool_uses_total=180（Bash=104、Edit=31）；事件流 527 条、时间跨度 4180 秒。深扫 stall=0、max_gap=40.6s、中途 stderr=0。交付对应提交 4b3dcae（5.1 冒烟 4 格与 6 项基架缺陷修复）与 12d9f38（5.2 README 定稿），merge c9d5381 于 12-04 18:01 合流。
  - 调查评估：在处置 spec build-ablation-eval-harness 时暴露。已核实事实：重新计算该 run 事件时间戳，间隔超 60 秒的空档共 8 段合计 2803 秒、最长 575.6 秒，均为工具执行期（pytest/沙箱构建类命令），与摘要 stall=0 口径一致（stall 只计 API 往返、剔除工具执行）——即 70 分钟时长几乎全部花在真实命令执行上，不是 API 空等。根因评估：证据只覆盖形态（轮数与耗时离群、无停滞无报错、Bash 调用 104 次），根因假说有二——(a) 任务打包过重（单 run 同时消化 5.1+5.2 两个任务及 6 项基架缺陷修复，交付规模与轮数相称），(b) 过程低效循环；事件流不足以在两假说间裁决，归因未定、多假说并存。与存量工作关系：该项目后续另有 2 轮验证修复循环（STATE 记 _impl_run_budget_used=3、全 SPEC 累计 _cost_usd=24.70），修复轮属验证门设计使然非浪费；活跃区与归档无处理 run 拆分粒度的 SPEC。结论：可观测的过程离群，未致实际损失，先监控取证再决定是否立项拆分纪律。
  - 建议：run 收尾即算组内分位，cost/时长/turns 任一超组中位 3 倍时落一条 admin 信号（现仅次日自省事后初筛可见）；对本 run 从 jsonl 做一次 turn 级复盘取证（Bash 序列是否存在重复试探），有证据后再评估 tasks.md 拆分粒度纪律，不凭单例立项。

- **planner 车道 API 停滞合计约21.6分钟且单run停滞占比近半**
  - 自进化：问题部分成立 / 建议部分合理 / — 不需要
  - 影响：窗口内 7 个 run 的 API 往返停滞（api-stall，即对 provider 请求长时间无响应的等待段）合计约 1294 秒≈21.6 分钟纯等待；最重的一例 planner-judge-build-ablation-eval-harness-1796384606-a1（planner 评审车道 run）停滞 276.7 秒占其 559 秒时长的 49.5%——近一半时间在等模型响应。全部被成功收尾消化，无失败。
  - 证据：数据摘要 api-stall 聚合 7 行 + 本人回源 run 档案重算核实：planner-judge-…-1796384606 重算 gaps>60s 为 n=3/total=276.7s/max=120.8s，planner-plan-add-evaluation-regression-suite-…-1796406430 重算 n=2/total=208.3s/max=124.0s，两行与摘要逐字段精确吻合；planner-plan-…-1796374292 摘要 stalls=4/total=466.4s/max=151.6s，重算为 n=5/total=555.3s（差额约 89 秒为工具执行段，口径差可解释）。车道级汇总最大 674.8 秒≈11.2 分钟，均未触 30 分钟告警阈值。
  - 调查评估：在处置 spec build-ablation-eval-harness 与 add-evaluation-regression-suite 的 planner/评审环节暴露。已核实事实：聚合数字经原始事件流重算回源为真（两行精确吻合、一行量级吻合）；停滞集中在 glm-5.3-flash provider 往返，事件流无中途 stderr，非框架侧缺陷。根因：provider 服务端迟滞，非本仓库可修；证据不足以裁决是配额限速还是服务波动。与存量工作关系：活跃区与归档无处理 provider 停滞的 SPEC；现行门是车道级 30 分钟告警阈值，本次最大单车道 11.2 分钟远未触达，即该门对「单 run 内近半时长的停滞」完全不可见。结论：真实但量级小的损耗，已被成功消化，暂无升级必要，值得加一个低成本观测点防累积。
  - 建议：保持 30 分钟车道告警阈值不变；增设单 run 级中粒度观测：run 收尾时若停滞合计超 5 分钟或停滞占比超 30%，落 admin 日志信号（只记录不升级）；信号连续多日命中再评估 provider 重试参数或换道，单日命中不动作。

### 失误
- **build-ablation-eval-harness 起草漏写中文title晋升lint连败两次**
  - 自进化：问题成立 / 建议合理 / — 不需要
  - 影响：SPEC build-ablation-eval-harness（消融评测基架）起草即被 Promotion lint（SPEC 晋升前的声明字段校验）拦下，产生 2 条引擎 ERROR（本地时间 12-04 16:43:04、16:43:08），约 3 分钟后由补丁提交 fc98d9db542 补一行 title 解除——直接损失轻，但属纪律明文在案下的执行遗漏，且与同日第二个 SPEC 的 lint 失误连发。
  - 证据：引擎日志 2026-12-04T08:43:04Z 与 08:43:08Z 两条 Promotion lint failed 'build-ablation-eval-harness'（中文标题存在性 lint 未通过：title 字段缺失，日志为 UTC 即本地 16:43）；修复提交 fc98d9db542（12-04 16:46，仅改 spec/changes/build-ablation-eval-harness/.spec.yaml +1 行）；STATE.md 记该 SPEC created=08:43Z 与 lint 失败时刻吻合。
  - 调查评估：在处置 spec build-ablation-eval-harness 起草时暴露。已核实事实：fenix-new skill（SPEC 起草规程）§2 与 §3.1.4 明文「生成并写入 5-25 字中文标题（add-spec-chinese-title，强制）」，本机全局 skill 与 fenixd 主树 skill 双双在案——起草 agent 未照强制步骤执行，可确定性归因为一次性执行遗漏（非规则缺失、非模板缺口）。时序换算：日志 UTC 与 STATE、提交时间三方吻合，卡死仅约 3 分钟，f2a7e73→fc98d9d→daa1a07 流水线无实质延误。与存量工作关系：中文标题纪律已蒸馏（add-spec-chinese-title），错误消息处方自足，无需重复立项；真正的价值是与同日 kind 写错一例连发，共同指向起草管道无本地预检的系统性缺口（见 improvements）。结论：轻量失误，单条不立项，并入预检改进统一覆盖。
  - 建议：不单独立项；由「起草后本地 lint 预检」改进统一覆盖——起草收尾自检 title 存在性与 deliverables 字段合法性后再提交。

- **add-evaluation-regression-suite 声明lint两处错晋升卡死八分钟**
  - 自进化：问题成立 / 建议合理 / — 不需要
  - 影响：SPEC add-evaluation-regression-suite（评测工具回归套件）由 admin 发起（提交 86e78fc，本地 12-05 01:30）即触发 3 条 Deliverables lint ERROR（交付物声明的 kind 写成非法值 modified、且漏 Docs Impact 字段），drafted（草稿态）晋升卡死约 8 分钟，由补丁提交 b0f5f0690cd（01:38）改回合法值 modify 并补 Docs Impact no_impact 解除。
  - 证据：引擎日志 2026-12-04T17:30:05Z、17:30:56Z、17:35:56Z 三条 Promotion lint failed（kind 非法 modified，合法值仅 new/modify/delete/reference；日志 UTC 即本地 01:30-01:36）；修复提交 b0f5f0690cd 提交自述「kind modified→modify、补 Docs Impact no_impact，解除 drafted 晋升卡死」；后续 cd01671（01:47 spec-review 成文）、55bb4e7（01:52 merge）显示流水线未受实质延误。
  - 调查评估：在处置 spec add-evaluation-regression-suite 发起时暴露。已核实事实：fenix-new skill L265-292 明文列出 kind 四值语义及「模式→正确 kind」对照表——规则在案仍写错，属执行遗漏而非规则缺失；时序经 UTC/本地换算三方核对（STATE created=17:29:59Z、日志、两次提交）一致，卡死 8 分钟后当场修复。与存量工作关系：与同日上午 build-ablation-eval-harness 漏 title 一例（见 mistakes 第 1 条）构成同日两 SPEC 各犯一种 lint 错——单例看是手滑，连发看是管道缺口：错误要等引擎晋升扫描才发现，修复靠人工补丁提交；活跃区与归档无 lint 预检相关 SPEC。结论：失误本身轻（8 分钟、1 笔补丁），系统性缺口转 improvements 立项。
  - 建议：由 improvements「SPEC 起草管道补交付声明本地预检」统一处理：起草提交前跑一次 lint dry-run，title 存在性、kind 枚举、Docs Impact 必填三项在入库前拦下。

### 可改进
- **SPEC 起草管道缺交付声明本地预检同日两例lint错连发**
  - 自进化：问题成立 / 建议合理 / ✓ 值得立项 · 处理：接受 · 删除：是
  - 影响：复发敞口：每个新 SPEC 起草只要声明字段出错，就要走「引擎晋升 lint 拦截→人工补丁提交→等下轮扫描重试」一轮往返——本窗口实测 2 例（漏 title、kind 写错），各耗 1 笔修复提交、晋升延迟 3-8 分钟；起草高频时该敞口按次计费，且依赖引擎日志 ERROR 才能被察觉。
  - 证据：mistakes 两条：build-ablation-eval-harness 漏中文 title（引擎日志 12-04 16:43 两条 ERROR，fc98d9db542 补 1 行修复）；add-evaluation-regression-suite kind 写成 modified 加漏 Docs Impact（引擎日志 12-05 01:30-01:36 三条 ERROR，b0f5f0690cd 修复）。两条被违反的规则在 fenix-new skill 均明文在案（title 强制步骤 §2/§3.1.4、kind 对照表 L265-292），且均为机器可校验字段。
  - 调查评估：在处置上述两个 SPEC 起草时暴露。已核实事实：两例失误的规则源头都是 fenix-new skill 明文条款，规则本身无缺口；缺口在管道时序——.spec.yaml 写入后到引擎晋升扫描前没有任何本地校验步骤，错误只能由引擎 30 分钟周期扫描（本窗口实测约 5 分钟重试一次）事后拦截。根因归属：系统性缺口（管道缺预检步骤），非单次手滑（同日两例不同字段）。与存量工作关系：spec/changes 活跃区仅两个已 pushed 的评测 SPEC、spec/archive 为空，无重复或已覆盖项。结论：值得立项的管道改进，目标明确、机器可校验、规则现成（复用晋升 lint 同一套校验），新 agent 可直接起草。
  - 建议：SPEC 提案：在 fenixd 引擎或 admin 起草流程增加 lint dry-run 入口（复用 Promotion lint 现有规则集，对 .spec.yaml 做 title 存在性、deliverables kind 枚举、Docs Impact 必填三查，0 错才允许起草收尾提交），并写入 admin 派单 checklist。

- **design D4 模板 regression 段示例列表形态与解析器实现冲突**
  - 自进化：问题成立 / 建议部分合理 / — 不需要
  - 影响：复发敞口：design.md 的 D4 regression 段示例写的是列表形态，与框架解析器实际要求的映射形态冲突；下个照模板或手册示例落位 regression 类段落的 SPEC/agent 会再踩一次，上轮实测代价是 implementer 现场裁决一轮（诊断自述：模板列表形态与框架实现冲突，按以实现为准采用映射）。
  - 证据：spec/changes/add-evaluation-regression-suite/design.md D4 段（L41-47）示例为 regression: 下 - cmd: 列表形态；同 SPEC 的 implementer run 诊断（STATE.md _impl_diagnosis，impl-add-evaluation-regression-suite-1796406430-a1）明文记录该冲突与「以实现为准采用映射」的裁决；.fenix/verify.yaml 实际落位为映射形态（regression: 直接跟 cmd:，提交 57d9c8c，fenix_verify_contract.py 自证三段全通）；知识页 regression-suite.md 只写了落位后的映射口径，未记「模板列表形态不可用」的警告。
  - 调查评估：在处置 spec add-evaluation-regression-suite 落位 verify.yaml regression 段时暴露。已核实事实：三处形态（design 模板列表、实现映射、知识页映射口径）均已读源确认分歧存在且未被回改。根因：design 成文时按直觉写 YAML 示例，未对照框架解析器实现验证形态。与存量工作关系：SPEC 已 pushed、知识页已蒸馏正确口径（2026-12-05 01:57 更新），但模板文本与裁决记录分离两处、缺一句显式警告，属文档一致性小缺口而非新能力；本车道微调口径下该裁决不属已蒸馏既有规则（知识页无此警告），可立项。结论：低成本修订项，附带回查上游手册示例。
  - 建议：修订 design.md D4 示例为映射形态并加一行注释「框架解析器按映射读取 regression 段，列表形态会解析失败」；同查 admin 手册「仅补 regression 段」流程的示例形态是否同为列表，一并改为映射并留痕。

## 2026-12-06

### 浪费
- **code-review单run停滞占墙钟逾七成，窗口纯等待约7.6分钟**
  - 自进化：问题成立 / 建议合理 / — 不需要
  - 影响：窗口内 2 个在飞 run 合计纯 API 等待 455.7 秒≈7.6 分钟（300.871+154.809），最重的 code-review-1796490238（对最近交付 evaluation 工具的台账评审 run）停滞 300.9 秒占其 419.7 秒墙钟的 71.7%；均被成功收尾消化、无返工损失，复发敞口为同类评审/修复 run 再次发生时单次约 5 分钟级纯等待。
  - 证据：run 档案 .fenix/runs/archive/code-review-1796490238.jsonl 终态 run_metrics 行：latency_stall_total_seconds=300.871、wallclock 419.726、stall_rounds=6:76.1s|10:157.5s|12:67.2s；告警 453a49bec0ea（run_stall_budget_warning，即单 run API 停滞累计越线的 warning 级信号）在 run 结束约 2 分钟后实时命中；stall_details 显示 3 次停滞请求体量 97148/276588/341674 字节，全部超过 97KB；code-fix-1796490658（修复执行 run）停滞 2 次合计 154.8 秒、单次最大 91.7 秒。
  - 调查评估：在处置 code-review-fix 车道（对已交付 evaluation 工具的台账评审与修复）时暴露。已核实：停滞数字经 run 档案回源，与告警 evidence 字段逐项一致，stall 只计 API 往返、剔除工具执行。根因归因写形态层：3 个停滞样本全部伴随大请求体量（>97KB），但样本仅 3，「大请求上行慢」与「provider 服务端波动」两假说无法裁决，根因未定、多假说并存。与存量工作关系：前日自省已立停滞条目并建议增设单 run 级观测——本轮 run_stall_budget_warning 机制实时命中说明该建议已由框架落地，无需再立项；另 2 条同型信号 7d9f6357256c、748785d79188（12-05 10:06 本地落告警，针对前日两个 planner run 的 208s/52.2% 与 466s/63.8%）为机制装载后的历史补扫，其数字已在前日条目人工回源覆盖，非新增损失；车道级 30 分钟阈值未触达。结论：损耗小且已有观测门在看守，不需新立项，值得沿 request_bytes 假说继续取证。
  - 建议：不立项；在 stall_details 已有的 request_bytes 字段上做聚合观测（对比停滞轮与非停滞轮的请求体量分布），连续多日复现「停滞轮均大请求」再评估上下文压缩或请求分片；该聚合可直接并入现有 run_stall_budget_warning 的 evidence 字段，不新增告警通道。

- **知识audit体检连续3轮零修复空转，4条锚点悬空悬置未处置**
  - 自进化：问题成立 / 建议部分合理 / — 不需要
  - 影响：audit 体检（知识库锚点与 lint 的周期巡检）连续 3 轮输出完全相同结果（修 0 / 转写 0 / 待人工 4 / 过 9），每轮仍落 1 笔 1 行 log 提交，窗口内 1 笔；同一 4 条「锚点悬空」（知识页内链接指向不存在的目标）待人工条目自 12-04 22:55 挂起至今未处置。复发敞口：audit 按日节拍运行期间，每天重复同结果提交，直至人工处置或条目移除。
  - 证据：spec/knowledge/log.md 第 8-11 行连续记录 12-04 22:55、12-05 00:01、12-06 00:04 三轮体检，结果逐字相同（修 0 / 转写 0 / 待人工 4 / 过 9）；对应提交 64c3340、54904d7、0d5bfd2 各 +1 行；.fenix/todo.md 2026-12-04 节 4 条「audit 待人工发现：…锚点悬空」条目（swebench-executor.md F2P/P2P、replay-scheduling.md 3/4、patient-sandbox.md 1/2、metrics-aggregation.md evaluation/runs/）在案未动。
  - 调查评估：在知识真相源维护环节暴露（非 SPEC 工作流）。已核实：log.md 与三笔提交内容一致，audit 每轮报相同 4 条待人工项，说明悬空锚点至今可复现未被修。根因：机器可机械判定的锚点悬空被设计为「待人工」流转，人工优先级低未处置属合理，系统性缺口在体检循环对「零变化结果」仍按节拍重复提交留痕、无去重。与存量工作关系：todo.md 已有 4 条对应条目在案，修复本身不重复立项；活跃区与归档无 audit 降噪相关 SPEC。结论：小量重复劳动（每轮 1 行提交 + 巡检算力），改进点明确——结果不变不去重提交、机械可修条目无自动通道，可作低成本改进。
  - 建议：audit 留痕去重：体检结果与上一轮完全一致时不新增 log 行、不产生提交（或仅内部计数累加），状态变化时才落 commit；同时给「锚点悬空」类条目开自动修复通道（链接目标可确认语义映射时自动改写链接，不可自动判定才转人工），消化掉悬置 36 小时以上的存量 4 条。

### 失误
- **SPEC收尾泄漏锁伴生文件，一例误入库一例挂未跟踪24小时**
  - 自进化：问题成立 / 建议合理 / — 不需要
  - 影响：with_file_lock（tasks.md 任务回写与验证修复段注入共用的 flock 文件锁机制）在两个 SPEC 目录各留下 1 个 0 字节 .tasks.md.lock 伴生文件：build-ablation-eval-harness 的一例已被误提交进仓库（将永久留在归档），add-evaluation-regression-suite 的一例自 12-05 01:52 起泄漏为未跟踪文件、污染 git status 约 24 小时；活跃区 SPEC 命中率 2/2。
  - 证据：git ls-files 含 spec/changes/build-ablation-eval-harness/.tasks.md.lock（0 字节，随收尾提交 6fc06ec 于 12-04 19:07 入库）；git status 唯一未跟踪项即 spec/changes/add-evaluation-regression-suite/.tasks.md.lock（0 字节，mtime 12-05 01:52:49，与该 SPEC tasks.md 最终写入同一秒）；.gitignore 无任何 lock 规则（grep 无命中）；.fenix/core/fs_utils.py:207-209 证实锁文件由 open(lock_path, "w") 创建且用后不删。
  - 调查评估：在 build-ablation-eval-harness 与 add-evaluation-regression-suite 两个 SPEC 的收尾环节先后暴露。已核实事实：锁文件是 flock 伴生物（释放靠进程关闭文件描述符，文件本体不删），残留 0 字节文件机械上无害——不阻断后续加锁（新进程对既有文件重新 flock 即可）；危害仅限仓库卫生，且模式确定复现：两个 SPEC 全部中招，未跟踪一例在窗口内至少经历 code-fix batch 的 10 笔提交周期（12-06 01:20-01:23）仍被携带展示。根因：系统性缺口——SPEC 收尾管道对伴生锁文件既无 finally 清理也无 gitignore 覆盖，而 spec/ 目录整体被跟踪，锁文件必然入库或必然挂未跟踪。与存量工作关系：活跃区与归档无锁文件卫生相关 SPEC；本日 code-fix 批次共解决台账 22 条（fix-progress.json rollup：resolved=22、ignored=0），其中无此条。结论：卫生级失误但 2/2 复现率，属管道缺口而非单次手滑，建议并入下轮 code-fix 顺手修，不单独立项。
  - 建议：.gitignore 增补 spec/**/.tasks.md.lock（或更广的 **/.*.lock 伴生锁模式）；下轮 code-fix 批次执行 git rm --cached spec/changes/build-ablation-eval-harness/.tasks.md.lock 把已入库实例移出版本控制；长期可在 with_file_lock 收尾路径评估删除锁文件（需先评估并发窗口内的重建竞态）。

### 可改进
- **框架代码盘外高频更新致daemon窗口内重启12次**
  - 自进化：问题部分成立 / 建议部分合理 / — 不需要
  - 影响：无已发生损失（窗口 3/3 run 成功、精确复核 ERROR=0、信号均被处理）；复发敞口：框架活跃演进日，daemon 每次代码更新都要走「30 秒陈旧检测→600 秒空闲确认→重启装载」链，旧代码平均多运行 10-30 分钟——窗口内 12 次重启对应约 2-6 小时的旧代码运行窗口，另有 5 条 stale_code info 告警构成告警流噪音。
  - 证据：.fenix/restart_history.jsonl 窗口内（12-04 18:18 ~ 12-05 13:18 UTC）12 次重启，对照 12-04 全天仅 1 次；admin_alerts.json 窗口内 5 条 stale_code info（fc0c326fb252、ea742e20cc88、d9b2fb0d2fa7、222829f2ad39、df9b1db40173，即 daemon 进程持旧代码的自愈类提示，evidence 均为「fenixd.py/core/**/*.py mtime 超进程启动 baseline」）；.fenix/core/*.py 盘外更新时点可数（本地时间）：alert_lifecycle.py 10:22、admin_store.py 10:43、admin_monitor.py 与 code_fix.py 同秒 10:56:16（批量拷贝特征）、agent_runner/ 13:21、admin_auto_exec.py 18:27，与重启时刻逐一对应；该目录不受 git 跟踪（git log -- .fenix/core 为空）。
  - 调查评估：在框架演进部署环节暴露（非本项目 SPEC 工作流）。已核实事实：文件 mtime、stale 告警、重启时刻三方时序吻合，自愈链路按设计工作，期间无 run 损失；且 12-05 10:06 本地（UTC 02:06:02）重启后 22 秒即落告警 7d9f6357256c、748785d79188（对前日 planner run 的停滞补扫），说明该次重启确有新观测代码装载、补扫为装载后首扫。根因写形态层：证据表明「更新→检测→延迟重启」链被高频触发，但「有意分批部署」与「更新源失控」两假说在本项目侧数据内无法裁决（前者的旁证是新告警类型出现，但不能排除其他写入方），根因未定、多假说并存。与存量工作关系：活跃区与归档无 daemon 部署节奏相关 SPEC。结论：纯观测项、无实际损失，建议聚焦部署批量化与重启合并，暂不立项。
  - 建议：框架侧把每日代码更新合并为 1-2 个批次落盘，减少 stale 检测触发次数；stale_code 自愈可加「基线短时多次刷新则顺延空闲确认」的重启合并逻辑；本项目侧保持 info 级自动降噪现状即可，无需人工队列介入。

## 2026-12-07

### 浪费
- **code-review 车道停滞连续第二日复现，停滞轮均伴大请求**
  - 自进化：问题成立 / 建议合理 / — 不需要
  - 影响：run code-review-1796576512（对 evaluation 评测工具 8 个文件的例行窗口评审 run）墙钟 329.6 秒中 153.6 秒为纯 API 等待（占 46.6%，第 6 轮 81.1 秒 + 第 11 轮 72.5 秒），低于告警线未触发任何信号；无已发生损失，复发敞口为同类评审 run 再次发生时单次约 2.5 分钟纯等待，且 code-review/code-fix 车道已连续两日出现停滞离群（前日 71.7% 已触发告警）。
  - 证据：run 档案 .fenix/runs/archive/code-review-1796576512.jsonl 终态 run_metrics 行：latency_stall_total_seconds=153.554、duration_s=329.575、stall_details 两轮 request_bytes=152007 与 335826 字节；admin_alerts.json 窗口内另有 2 条 run_stall_budget_warning（单 run 停滞累计越线的 warning 级留痕信号，id 62 位十六进制、2026-12-06 22:36 本地环境恢复后补扫产生）分别针对前日 code-review-1796490238（301 秒/71.7%）与 planner-plan-add-evaluation-regression-suite-1796406430-a1（208 秒/52.1%）；告警阈值见 .fenix/core/admin_monitor.py:1166-1170（RUN_STALL_BUDGET_TOTAL_SECONDS=300 秒、RUN_STALL_BUDGET_WALL_RATIO=0.5），本轮 153.6 秒/46.6% 双线均未触及。
  - 调查评估：在 code-review 例行窗口评审车道暴露（非 SPEC 工作流）。已核实事实：停滞数字与停滞轮清单经 run 档案回源，与阈值源码口径一致；停滞轮样本累计 5/5 请求体量超 9.7 万字节（前日 97148/276588/341674 + 本日 152007/335826）。根因写形态层：run_metrics 的 stall_details 只记停滞轮、无非停滞轮体量基线，「大请求上行慢」与「provider 服务端长尾（网关排队/长上下文 prefill 本就常见于大请求）」两假说均兼容 5/5 相关性，无法裁决，根因未定、多假说并存。与存量工作关系：前日条目已建议「对比停滞轮与非停滞轮请求体量分布」，但数据面根本不留存非停滞轮 request_bytes，该建议无法执行；归档 SPEC evo-add-run-stall-budget-warning 已落地告警档与本条不重复。结论：单次损耗小（2.5 分钟）且已有告警面看守，真实缺口在取证数据面而非告警面，先补数据再谈立项。
  - 建议：扩展 run_metrics 的 stall_details 记录口径，为全部 latency 轮次（含非停滞轮）留存 request_bytes（如每 run 追加一行轮次体量摘要数组），使「停滞轮与非停滞轮体量分布」对照可算；聚合结果并入现有 run_stall_budget_warning 的 evidence 输出，不新增告警通道。

### 失误
- **harness CLI 探针报不可达，车道中断 93 分钟无损失**
  - 自进化：问题部分成立 / 建议合理 / — 不需要
  - 影响：major 级升级告警（告警 0e01dc8c740c，lane_env_unavailable，即 arbiter 裁决/repair 修复车道的环境健康探测报不可达）自 2026-12-06 21:02 本地登记至 22:35 本地自动关闭，两车道不可用 93 分钟；窗口内活跃区恰无在飞 SPEC，前置自检拦截未造成实际派发损失，复发敞口为在飞期间裁决/修复派发被阻塞。
  - 证据：admin_alerts.json 首条记录：created=2026-12-06T13:02:19+00:00、handled_by=auto-resolve（14:35:27 UTC，resolve_note 为「车道前置探针转 healthy（periodic）：CLI 可达 + 凭据路由可解析」）；evidence 回显「harness 可执行文件 'claude' 不在当前 PATH 中（PATH=/usr/local/sbin:/usr/local/bin:...）」。当前静态核查：/usr/local/bin/claude→/root/.local/bin/claude→versions/2.1.325 两级软链分别落盘于 11-09/11-24、三个版本文件齐全、claude --version 正常返回 2.1.325、.fenix/systemd.env 的 PATH 恰含 /usr/local/bin。
  - 调查评估：在框架车道环境周期巡检环节暴露（非 SPEC 工作流，窗口内无 SPEC 处置）。已核实事实：告警登记与自动关闭时序在案；但当前文件系统快照与「不在 PATH」的报障矛盾——PATH 含 /usr/local/bin 且软链链路 12 天未变，现查 which 命中。根因未定、多假说并存：(a) 21:02 时点软链/挂载瞬态不可达且已自愈；(b) 探针运行环境实际 PATH 与 evidence 回显不一致（构造缺陷）；(c) 探针误报。当前快照无法回放 21:02 时点状态，证据只覆盖「报障-恢复」形态，不足以裁决——确定的缺口是取证面：evidence 只回显 PATH 字符串，不含 which -a、软链 readlink、目标 stat 等结构快照，复发时仍无法在告警内裁决。与存量工作关系：活跃区与归档无车道环境探针取证相关 SPEC。结论：零实际损失但属 major 级车道中断，值得一次定向取证加固而非立项。
  - 建议：lane_env 探针在登记 lane_env_unavailable 时把取证快照附进 evidence（which -a claude 输出、软链 readlink -f 结果、目标文件 stat、探针进程自身 os.environ['PATH']），下次复发即可在告警内直接裁决三假说；同时核对探针所用 PATH 与 systemd.env 的一致性。

- **锁伴生文件清理建议落空，两例泄漏延续第三日**
  - 自进化：问题成立 / 建议合理 / — 不需要
  - 影响：昨日已立条的 with_file_lock（tasks.md 写入共用的 flock 文件锁机制）伴生 .lock 泄漏两例至今未清：build-ablation-eval-harness 的 0 字节 .tasks.md.lock 仍在 git 跟踪中（将随 SPEC 归档永久入库），add-evaluation-regression-suite 的一例仍挂未跟踪污染 git status（至本日已约 3 天）；窗口内 12-07 01:11 的 code-fix batch（7 笔修复提交）未触碰任何 spec/ 下文件，昨日「下轮 code-fix 顺手修」的执行预期落空。
  - 证据：git ls-files 仍含 spec/changes/build-ablation-eval-harness/.tasks.md.lock；git status 唯一未跟踪项仍为 spec/changes/add-evaluation-regression-suite/.tasks.md.lock；code-review-1796576512 的 manifest files 清单 8 个文件全部位于 evaluation/ 与 data/path2/，本轮台账 14 条无一涉及 spec/ 目录，故 code-fix-1796576841 的 7 笔提交（ba24acc/59d64e5/0e2bf0b/4284b22/6544293/f6a404d/9b15144）全部落在评测工具文件上。
  - 调查评估：在 code-review→code-fix 车道闭环环节暴露，是对昨日条目执行路径的显式更正（不回改昨日原文）。已核实事实：code-fix 车道的输入是台账条目（items.jsonl），.lock 不是台账条目，而例行 code-review 窗口扫描的文件清单也不含 spec/ 目录——「等下轮 code-fix 顺手修」的通道在机制上不存在，昨日建议错判了执行载体（失误在本轮建议本身）。根因维持昨日判定：SPEC 收尾管道对伴生锁文件既无 finally 清理也无 gitignore 覆盖，属系统性缺口非单次手滑。与存量工作关系：两例无任何在飞 SPEC 或自动化通道在处理，活跃区与归档无相关 SPEC。结论：危害仍限仓库卫生，但模式已三度复现（2 例泄漏 + 1 次落空建议），需显式执行载体而非继续搭车。
  - 建议：.gitignore 增补 `**/.tasks.md.lock` 规则一次性覆盖所有 SPEC 伴生锁，杜绝后续 SPEC 复现入库或挂未跟踪；已入库一例用 git rm --cached spec/changes/build-ablation-eval-harness/.tasks.md.lock 移出跟踪，随下一次框架卫生类 SPEC 或人工顺手提交落地，不再挂在 code-fix 车道预期上。

### 可改进
- **知识 audit 体检第 4 轮同结果空转提交，悬置约 49 小时**
  - 自进化：问题成立 / 建议部分合理 / — 不需要
  - 影响：audit 体检（知识库锚点与 lint 的周期巡检）连续第 4 轮输出逐字相同结果（修 0 / 转写 0 / 待人工 4 / 过 9）并各落 1 笔提交，窗口内 1 笔（提交 bd5e15d，12-07 00:01）；同一 4 条「锚点悬空」（知识页内链接指向不存在目标）待人工条目自 12-04 22:55 悬置约 49 小时；复发敞口为按日节拍每日 1 笔空转提交，直至人工处置或框架侧降噪落地。
  - 证据：spec/knowledge/log.md 尾部 4 行 lint|audit 记录（12-04 22:55、12-05 00:01、12-06 00:04、12-07 00:01）结果逐字相同；窗口内对应提交 bd5e15d（+1 行）；.fenix/todo.md 2026-12-04 节 4 条「audit 待人工发现：…锚点悬空」条目未动（swebench-executor.md F2P/P2P、replay-scheduling.md 3/4、patient-sandbox.md 1/2、metrics-aggregation.md evaluation/runs/）。
  - 调查评估：在知识真相源维护环节暴露（延续昨日判定，本条仅更新进度：3 轮→4 轮、悬置 36 小时→49 小时）。已核实事实：4 轮记录与提交逐一在案，audit 每轮报相同 4 条待人工项，悬空锚点持续可复现未被修。根因维持昨日判定：体检循环对零变化结果仍按节拍重复提交留痕、机械可修条目无自动通道，系统性缺口；两项建议（结果一致不落提交、锚点悬空自动修复通道）属框架侧改动，本项目车道按纪律不自行修改框架代码，未落地属预期，空转延续非新增损失形态。与存量工作关系：todo.md 已有 4 条对应条目在案，修复本身不重复立项；活跃区与归档无 audit 降噪相关 SPEC。结论：与昨日判定一致，维持低成本改进待框架侧立项，本条不新增建议。
  - 建议：维持昨日建议不变（体检结果与上轮完全一致时不新增 log 行与提交；给锚点悬空开自动修复通道，链接目标可确认语义映射时自动改写、不可判定才转人工）；框架侧立项时可直接引用本系列条目的 4 轮证据链。

## 2026-12-08

### 浪费
- **pytest输出解析正则三晚连补三轮，两轮属可避免返工**
  - 自进化：问题成立 / 建议合理 / — 不需要
  - 影响：同一对 pytest verbose 输出解析正则连续三晚各打一轮补丁（12-06 函数段加 []- → 12-07 路径段加连字符 → 12-08 换 [^\s:]+ 收口），其中 12-07、12-08 两轮属可避免返工；期间 F2P（fail-to-pass，SWE-bench 判定里必须被补丁修复的测试集）假阴性判 fail 的风险在评测判定链存活两晚，复发敞口为每轮夜间评审+修复循环的实测成本 $5.25–$8.27。
  - 证据：字符类演变实测自四个提交的文件内容逐版比对：fd5320e（12-04 初版提交，函数段 [\w\.]+）→ 8c2aea8（12-06 修复批次提交，函数段 [\w\.\[\]-]+）→ f6a404d（12-07 修复批次提交，路径段 [\w/\.-]+ 补连字符）→ c1ed3b4（12-08 修复批次提交，函数段 [^\s:]+ 全收口）；每轮补丁恰好只覆盖前一晚评审发现（12-06 评审发现「不识别参数化测试名」、12-07 发现「路径字符类不含连字符」、12-08 发现「参数内容含 / 或逗号的结果行被静默丢弃」），三个发现标题互不重复但落在同一对正则上。
  - 调查评估：问题源：夜间计划性 code-review（评审车道）处置 build-ablation-eval-harness（12-04 交付的消融评测基架 SPEC）交付物 run_swebench.py 时暴露。核实：四个提交的正则字符类逐一 git show 比对属实，三晚发现与修复一一对应，无核实障碍。根因（形态层已证）：每轮修复只精确覆盖评审举出的单一样例，从未按输入字母表一次拓宽——pytest 参数化 ID 的字符空间开放（/、,、: 都会出现），逐字符打地鼠必然多轮。与存量关系：add-evaluation-regression-suite（12-05 交付的回归测试套件 SPEC）产出的 tests/ 黑盒套件锁定的是 CLI 退出码/stderr 契约面、不含解析语义夹具，故 D5 回归门三晚都放行了这类缺陷，属覆盖缺口而非重复建设。结论：直接浪费限于两轮返工与缺陷潜伏窗口，金额不大，但「最小补丁循环」模式可复制到其他解析器，值得对解析类修复立一次性到位的规矩。
  - 建议：解析类修复一次到位：从真实数据集（xarray/astropy 等参数化任务）抽取测试 ID 语料做夹具回归，或改用 pytest json report 结构化输出替代行正则解析；修复须附语料夹具而非单样例验证。

### 失误
- **12-06修复的兼容注释超出实现，两晚后major复发**
  - 自进化：问题成立 / 建议合理 / ✓ 值得立项 · 处理：待处理 · 删除：是
  - 影响：12-06 夜间修复在 run_swebench.py 写入注释声明「兼容参数内容含 / 等字符的条目」，但同提交的解析正则字符类并未包含 /，能力声明超出实现；该缺口潜伏两晚后于 12-08 被评审判为 major（结果行静默丢弃 → F2P 假阴性判 fail），当晚才收口。已发生代价：major 级判定缺陷存活 2 天，外加一轮夜间评审+修复循环（实测 $7.39）。
  - 证据：git log -S 锁定注释「兼容参数内容含 / 等字符的条目」仅由 8c2aea8（12-06 01:20 的 code-fix 批次提交）引入且现存于 run_swebench.py:397；同提交函数段字符类实测为 [\w\.\[\]-]+（不含 /）；12-08 评审 run（code-review-1796662951）major 发现原文即引用该注释与正则的矛盾，修复由 c1ed3b4 将函数段改为 [^\s:]+ 完成。
  - 调查评估：问题源：夜间评审处置 build-ablation-eval-harness 交付物时暴露，错误本体出自 12-06 的 code-fix（台账修复）run。核实：注释来源、字符类内容、发现原文三处互证成立，修复自述与实现同 commit 可比对，归因链完整。根因：修复 run 只回归验证了原发现的单一样例（test_foo[param-1]），兼容性注释按意图而非实测写出——框架对「注释里的能力声明」无任何一致性约束。与存量关系：code-fix 车道 D5 回归门跑的 tests/ 契约套件不含解析夹具，拦不住注释与实现漂移；知识域 ablation-evaluation 既有能力页无「声明须以实测为界」类规则，非重复。结论：属执行层失误（修复完整性 + 声明纪律双重缺口），声明纪律部分是可立即执行的流程约束，解析夹具部分由解析类改进覆盖。
  - 建议：code-fix 修复涉及输入空间（正则/字符类/枚举）时 MUST 做输入字母表枚举+语料夹具回归，注释中的兼容性声明只允许写实测覆盖范围；在 code-fix 台账条目模板加「声明与实现一致性自查」检查项。

### 可改进
- **同批文件4晚评审修复循环未收敛，缺退出判据**
  - 自进化：问题成立 / 建议部分合理 / — 不需要
  - 影响：12-04 交付的评测工具 7-8 个文件连续 4 晚被夜间 code-review 全量重扫修复，major 级发现 4→2→1→5 不降反升（12-08 晚 5 个为四晚最高），四晚合计消耗 $27.36、约 86 分钟 API，且车道无收敛/退出判据，循环可无限自持。
  - 证据：四份夜间评审范围清单（manifest-code-review-1796403655/1796490238/1796576512/1796662951）文件集重合为同批 7-8 文件；四晚评审产物（out-code-review-*.jsonl）发现数实测 21/22/14/17（major 4/2/1/5）；8 个 run 档案 cost 实测合计 $27.36（评审 $6.75 + 修复 $20.61）；git log --diff-filter=A 证实 7 个文件均 12-04 入库（fd5320e、a947ee4、f2a7e73 等）。
  - 调查评估：问题源：夜间 code-review 车道处置 build-ablation-eval-harness 与 add-evaluation-regression-suite 两个已交付 SPEC 的共同交付物时暴露。核实：发现计数、成本、入库时间三类证据均为档案实测，无转引。形态层结论：每夜 fix 批次改动同一批文件 → 文件再入次夜评审窗口 → 重扫循环自持；major 计数未随修复递减（12-08 反弹至 5），四晚 12 个 major 逐晚标题比对均为互不重复的新缺陷，说明批次缺陷存量深、循环有真实产出但也无终止条件——既有产出又有无界敞口。与存量关系：知识域 ablation-evaluation 七能力页均为实验基架规则，无评审收敛判据类条目；spec/changes/ 现存两 SPEC 均不涉车道行为，非重复立项。结论：系统性缺口（车道缺收敛门），证据已足以立项。
  - 建议：立项「code-review 车道收敛门」：同一文件集连续 2 晚 0 major 即移出重扫范围、降频抽检；启用前对 12-04 批次先做一次专项深修清掉 major 存量；判据写入车道配置而非口头约定。

- **data/path2三脚本零测试覆盖，D5回归门空转**
  - 自进化：问题成立 / 建议合理 / — 不需要
  - 影响：种子数据流水线三脚本（data/path2 下 scan_archive/select30/pin_snapshot，构建评测候选清单与快照清单的工具）完全不在 tests/ 黑盒套件覆盖内，code-fix 车道的 D5 回归门（合回前跑 tests/ 的回归关卡）对其形同虚设；12-08 晚 5 个 major 中 2 个落在这三脚本上，当晚修复仅以 py_compile（语法编译检查，无行为验证）收尾，无任何行为级回归防线。
  - 证据：tests/ 目录仅 5 个模块对应 evaluation/ 五工具，grep 全 tests/ 无任何对 scan_archive/select30/pin_snapshot 的引用（唯一命中 test_build_sandboxes.py:19 引 snapshot_manifest.json 夹具路径）；今晚 fix run（code-fix-1796663428）的测试命令为 pytest tests/test_run_swebench.py tests/test_run_replay.py tests/test_aggregate_metrics.py tests/test_build_sandboxes.py，不含 path2 且对应测试文件不存在；两个 major：scan_archive 的 RUN_FILE 正则把名称自带 6 位以上数字尾段的 spec 截短致 run_count 恒 0（c078f5c 修复）、select30 的 take() 选取循环不复查 diversity_ok 可突破每域最多 3 条约束（33ec630 修复）。
  - 调查评估：问题源：夜间评审处置 build-ablation-eval-harness 交付物时暴露，缺口本体可归到 add-evaluation-regression-suite 的章程边界。核实：覆盖缺口以 tests/ 目录清单+grep 实证；两个 major 的存在与修复以评审产物与 fix commit 实证。根因（形态层）：add-evaluation-regression-suite 明确把章程定为「evaluation/ 五工具」，path2 三脚本不在章程内属有意排除，但排除后未给它们任何替代防线，夜间评审成了唯一安全网——恰好是最贵的防线（每次 path2 缺陷潜伏≥1 天才被发现）。与存量关系：非重复立项，是对 regression-suite 能力页章程的边界补全；该页已蒸馏的夹具纪律（tmp 目录自造样本、不依赖实验残留）可直接沿用。结论：值得小规模立项，二选一——补最小契约测试，或显式豁免并留痕风险归属。
  - 建议：为 data/path2 三脚本扩 tests/ 最小黑盒契约用例（退出码/stderr 关键词/产物 JSON 形状，沿用 tmp 夹具纪律），并在 regression-suite 能力页补记章程边界变更；若评估后决定不补，则在能力页显式记录「path2 由夜间评审兜底」的风险归属。

## 2026-12-09

### 浪费
- **code-review 停滞连续第三日，窗口纯等待约 6 分钟**
  - 自进化：问题成立 / 建议合理 / — 不需要
  - 影响：窗口内两个 run 的 API 停滞（api-stall，对模型服务请求长时间无响应的等待段）合计 370 秒≈6.2 分钟纯等待，其中 code-review-1796749342（例行窗口评审 run）停滞 287.0 秒、占其墙钟 640.1 秒的 44.8%，距告警双线（累计 300 秒/占比 50%）分别差 13 秒与 5.2 个百分点，未产生任何信号；两 run 均成功收尾无已发生损失，复发敞口为同类评审 run 再次发生时单次约 5 分钟级纯等待，近三日累计观测停滞约 824.5 秒≈13.7 分钟。
  - 证据：数字经 run 档案回源：code-review-1796749342.jsonl 终态 run_metrics 行的 stall_details（停滞轮明细）3 轮——第 5/19/23 轮分别 108.7/64.2/114.1 秒、request_bytes（请求体量）63108/343469/449293 字节，latency_grade_counts（逐轮延迟分级）info=3、warning=0；code-fix-1796749982.jsonl 第 9 轮停滞 83.0 秒、请求 85179 字节；阈值源码 .fenix/core/admin_monitor.py:1166 与 :1170（300 秒/50%）双线未触，admin_alerts.json 全库仅 8 条且窗口内 0 条。
  - 调查评估：在 code-review→code-fix 例行车道（对已交付 evaluation 评测工具的周期评审与修复，窗口内 15 条台账单 run 全清）暴露。已核实事实：停滞连续第三日出现（12-06 301 秒/71.7% 已告警、12-07 153.6 秒/46.6%、本日 287 秒/44.8%），数字经档案回源逐项一致；新增关键证据是第 5 轮停滞请求仅 63108 字节，打破前两日「停滞轮体量全部超 9.7 万字节」的 5/5 相关（累计 6 轮中 5 轮超 15 万、1 轮 6.3 万）——「大请求上行慢」假说被削弱但未被证伪（63KB 仍非小请求、单例反例）。根因仍只能写形态层：「大请求上行慢」与「provider 服务端长尾」两假说并存无法裁决，因为取证面缺口未补——latency_rounds=24 仅是轮次计数、stall_details 只记停滞轮，非停滞轮体量不留存，12-07 建议的全轮次体量对照至今无法计算（agent_runner/latency.py mtime 12-05 10:12、runner.py 12-05 13:21 未再更新）；12-05 建议的单 run 级观测（停滞超 5 分钟或占比超 30% 落只记录不升级信号）也未落地——本日 44.8%>30% 本应命中而无任何信号。与存量工作关系：归档 SPEC evo-add-run-stall-budget-warning 已覆盖告警面，活跃区与归档无观测面相关 SPEC，两项观测面建议均待框架侧落地（本项目车道按纪律不改框架代码，未落地属预期但需保持催办可见）。结论：单日损失小，但三日同型证据加一条反例已足够支撑一次小型框架改动，重点在补数据面而非新告警。
  - 建议：框架侧在 agent_runner/latency.py 构造 stall_details 的同一处为全部延迟轮次（含非停滞轮）留存 request_bytes（并行数组或每轮摘要），使停滞轮/非停滞轮体量分布对照可算；同时把 12-05 提的单 run 级观测（停滞合计超 5 分钟或占比超 30% 落只记录不升级的 info 信号）一并落地——两处改动同属一条代码路径，可一个批次完成。

### 失误
- **SPEC 锁伴生文件泄漏第四日，双实例仍未清理**
  - 自进化：问题成立 / 建议合理 / — 不需要
  - 影响：仓库卫生级失误延续第 4 天：spec/changes/add-evaluation-regression-suite/.tasks.md.lock（SPEC 收尾 flock 锁的 0 字节伴生文件）挂未跟踪持续污染 git status，build-ablation-eval-harness 的同型实例仍在 git 跟踪中（将随归档永久入库）；无功能损失，复发敞口为每个新 SPEC 收尾再泄漏 1 例（既有 SPEC 命中率 2/2）。
  - 证据：git status 唯一未跟踪项仍为 spec/changes/add-evaluation-regression-suite/.tasks.md.lock（mtime 12-05 01:52）；git ls-files 仍含 spec/changes/build-ablation-eval-harness/.tasks.md.lock；窗口内修复提交 9784ce0 与 merge b94c4b1（12-09 01:24-01:25）未触碰——code-fix 车道输入仅台账条目、该通道机制上不存在，12-07 判定维持；新增旁证：fs_utils.py:227（with_file_lock 的锁文件创建点，用后不删）泄漏面更广，.fenix/ 下另有约 20 个 .lock 伴生（如 .fenix/code-review/.fix-progress.json.lock、.fenix/verify-progress/ 两个 SPEC 目录各 3 个），因 .fenix 不入库而无 git 影响，佐证泄漏是锁机制通病而非 spec/ 特例。
  - 调查评估：延续 12-06/12-07 判定的进展更新（泄漏第 4 天）。已核实事实：双实例原样在案，窗口内无任何 SPEC 活动（两个 SPEC 均处 pushed 终态、无新 SPEC 起草），12-07 预期的修复载体（下次框架卫生类 SPEC 或人工顺手提交）未出现属环境使然，非建议再次落空的执行失误；窗口内唯一的项目侧提交是评测工具修复批次（9784ce0，15 条台账、8 文件 +214/-85），不涉及 spec/ 卫生。根因维持系统性缺口判定：fs_utils.with_file_lock 用后不删 + .gitignore 无锁规则，非单次手滑。与存量工作关系：活跃区与归档无锁卫生相关 SPEC，本日 code-fix 批次 15 条全部是评测工具代码缺陷、无一涉及仓库卫生。结论：危害仍限仓库卫生，但 4 天 2 实例加泄漏面扩展到 .fenix/ 全域的证据，说明执行载体应显式化（一笔专用提交）而非继续等窗口搭车。
  - 建议：用一笔项目侧卫生提交一次性落地两动作：.gitignore 增补 `**/.tasks.md.lock`（或更广 `**/.*.lock`），并 git rm --cached spec/changes/build-ablation-eval-harness/.tasks.md.lock 把已入库实例移出跟踪；由 admin 顺手提交或并入下次含项目侧文件变更的批次，不再挂在 code-fix 台账预期上。框架侧长期解法（with_file_lock 收尾 finally 清理）维持 12-06 建议。

### 可改进
- **知识 audit 第 6 轮同结果空转，悬空条目悬置 5 天**
  - 自进化：问题成立 / 建议部分合理 / — 不需要
  - 影响：audit 体检（知识库锚点与 lint 的周期巡检）连续第 6 轮输出逐字相同结果（修 0 / 转写 0 / 待人工 4 / 过 9）并各落 1 笔提交，窗口内 1 笔；4 条「锚点悬空」（知识页内链接指向不存在目标）待人工条目自 12-04 22:55 悬置约 5 天；复发敞口为按日节拍每日 1 笔空转提交，直至人工处置或降噪落地。
  - 证据：spec/knowledge/log.md 尾部 6 行 lint|audit 记录（12-04 22:55 起每日 1 行至 12-09 00:03）结果逐字相同；窗口内对应提交 dd5be1d（12-09 00:03，仅 spec/knowledge/log.md +1 行）；todo.md 2026-12-04 节 4 条锚点悬空条目未动（swebench-executor.md F2P/P2P、replay-scheduling.md 3/4、patient-sandbox.md 1/2、metrics-aggregation.md evaluation/runs/）。
  - 调查评估：延续 12-06/12-07 判定的进展更新（4 轮→6 轮，悬置 49 小时→约 5 天）。已核实事实：6 轮记录与提交逐一在案，同 4 条悬空每轮可复现未被修。根因维持：体检循环对零变化结果仍按节拍重复提交留痕、机械可修条目无自动修复通道，系统性缺口；降噪与自动修复均属框架侧改动，本项目车道按纪律不自行修改框架代码，未落地属预期、空转延续非新增损失形态。与存量工作关系：todo.md 已有 4 条对应条目，修复本身不重复立项；活跃区与归档无 audit 降噪相关 SPEC。结论：维持既有判定，本条仅为保持催办可见的进展更新，不新增建议。
  - 建议：维持 12-06 建议：体检结果与上一轮逐字一致时不新增 log 行、不落提交（状态变化才落 commit）；给锚点悬空开自动修复通道（链接目标语义可确认时自动改写，不可判定才转人工），优先消化悬置 5 天的存量 4 条。

## 2026-12-10

### 浪费
- （当日无）

### 失误
- **SPEC锁伴生文件泄漏第5天，双实例仍未清理**
  - 自进化：问题成立 / 建议部分合理 / — 不需要
  - 影响：仓库卫生级失误延续第 5 天：add-evaluation-regression-suite 的 0 字节 .tasks.md.lock（SPEC 收尾 flock 锁的伴生文件）挂未跟踪持续污染 git status，自 12-05 01:52 起已约 5 天；build-ablation-eval-harness 的同型实例仍在 git 跟踪中（将随 SPEC 归档永久入库）；无功能损失，复发敞口为每个新 SPEC 收尾再泄漏 1 例（活跃区 2 个 SPEC 命中率 2/2）。
  - 证据：git status 唯一未跟踪项仍为 spec/changes/add-evaluation-regression-suite/.tasks.md.lock；git ls-files 第 37 行仍含 spec/changes/build-ablation-eval-harness/.tasks.md.lock；窗口内 5 笔提交（c817c87/d5c6eeb/075c815/2e7ba2b 四笔评测工具修复、4e0645d 一笔 audit 留痕）无一触碰 spec/ 下锁文件；.fenix/stray_untracked_registry.json（框架的游离未跟踪文件登记表）已登记该文件，first_seen 2026-12-04T17:53:07Z、escalated_at 为空（仅登记、未升级告警）。
  - 调查评估：延续 12-06/12-07/12-09 判定的进展更新（泄漏第 5 天）。在 SPEC 收尾管道环节暴露，本次回源复核：双实例原样在案（git ls-files 与 git status 均重新核实）。已核实事实：窗口内 code-fix 车道修复的 10 条台账（code-review 输出的缺陷清单）全部是 evaluation/ 与 data/path2/ 工具缺陷（四笔提交改动面可证），机制上不含仓库卫生类条目，「下轮批次顺手修」通道不存在，专用卫生提交载体未出现属环境使然而非新失误。根因维持系统性缺口判定：.fenix/core/fs_utils.py 的 with_file_lock（tasks.md 任务回写与验证修复段注入共用的 flock 文件锁机制）锁文件用后不删，叠加 .gitignore 无锁规则，非单次手滑。与存量工作关系：活跃区（add-evaluation-regression-suite、build-ablation-eval-harness 均已 pushed 终态）与归档均无锁卫生相关 SPEC。结论：危害仍限仓库卫生，但连续 4 天搭车预期落空说明执行载体必须显式化为一笔专用提交。
  - 建议：用一笔专用卫生提交一次性落地两动作：.gitignore 增补 `**/.tasks.md.lock` 规则，并 git rm --cached spec/changes/build-ablation-eval-harness/.tasks.md.lock 把已入库实例移出跟踪；框架侧长期解法（with_file_lock 收尾 finally 清理锁文件，需先评估并发窗口重建竞态）维持 12-06 建议不变。

### 可改进
- **知识audit第7轮同结果空转，悬空锚点悬置约5天**
  - 自进化：问题成立 / 建议部分合理 / — 不需要
  - 影响：audit 体检（知识库锚点与 lint 的周期巡检）连续第 7 轮输出逐字相同结果（修 0 / 转写 0 / 待人工 4 / 过 9）并各落 1 笔提交，窗口内 1 笔；4 条锚点悬空（知识页内链接指向不存在目标）待人工条目自 12-04 22:55 悬置约 5 天；复发敞口为按日节拍每日 1 笔空转提交，直至人工处置或框架侧降噪落地。
  - 证据：spec/knowledge/log.md 尾部 3 行（12-08 00:04、12-09 00:03、12-10 00:01）结果逐字相同，全文累计 7 行待人工记录；窗口内对应提交 4e0645d（12-10 00:01，仅 spec/knowledge/log.md +1 行）；抽查 metrics-aggregation.md:30 仍引用悬空锚点 evaluation/runs/（实验残留目录，回归套件夹具纪律已明确不得作测试固定依赖）。
  - 调查评估：延续 12-06/12-07/12-09 判定的进展更新（6 轮→7 轮，悬置约 5 天）。在知识真相源维护环节暴露。已核实事实：7 轮记录与提交逐一在案（log.md 回源 + git show 4e0645d 核实仅 +1 行），同 4 条悬空（swebench-executor.md F2P/P2P、replay-scheduling.md 3/4、patient-sandbox.md 1/2、metrics-aggregation.md evaluation/runs/）每轮可复现未被修，本次抽查 metrics-aggregation.md:30 锚点仍在。根因维持：体检循环对零变化结果仍按节拍重复提交留痕、机械可修条目无自动修复通道，系统性缺口；降噪与自动修复均属框架侧改动，本项目车道按纪律不自行修改框架代码，未落地属预期、空转延续非新增损失形态。与存量工作关系：todo.md 已有 4 条对应悬空条目在案，修复本身不重复立项；活跃区与归档无 audit 降噪相关 SPEC。结论：维持既有判定，本条仅为保持催办可见的进展更新，不新增建议。
  - 建议：维持 12-06 建议：体检结果与上一轮逐字一致时不新增 log 行、不落提交（状态变化才落 commit）；给锚点悬空开自动修复通道（链接目标语义可确认时自动改写、不可判定才转人工），优先消化悬置约 5 天的存量 4 条。

## 2026-12-11

### 浪费
- **code-review车道停滞复发，单轮253秒创新高**
  - 自进化：问题部分成立 / 建议部分合理 / — 不需要
  - 影响：12-11 晚例行代码评审 run 的 443.8 秒墙钟里 370.1 秒（83.4%）是 API 往返空等，纯等待比例与单轮停滞时长（253.4 秒）均为该车道 7 晚以来最高；同车道近 7 晚 5 晚有停滞、累计空等约 1173 秒（约 19.6 分钟，两评测车道合计约 23.5 分钟），复发敞口为最坏晚约 6 分钟/晚持续空等。
  - 证据：告警 17f5294ae79c（run_stall_budget_warning，单 run API 停滞累计越线告警，阈值 stall_total>300 秒或占墙钟>50%）12-11 01:12 触发；终态 run_metrics 行（.fenix/runs/archive/code-review-1796922174.jsonl）实测 latency_stall_total_seconds=370.098、wallclock=443.76、stall_rounds=4:253.4s|6:116.7s，停滞轮 request_bytes 达 248KB/319KB；对照 12-06 同型告警 ff4f4a33ce02（301 秒/71.7%）。
  - 调查评估：在夜间例行 code-review 车道（评审近 24 小时变更文件、产出缺陷台账 code-review items 供当晚修复）暴露。已核实事实：告警与 run jsonl 逐字段回源一致；该 run 成功收尾（16 turns、8 次工具调用、产出 7 条台账并当晚全部修复），停滞不是逻辑缺陷而是 provider（bigmodel.cn/glm-5.3-flash）对大上下文请求的长尾往返——停滞轮均伴大请求，与 12-07 既有条目形态一致。逐晚回源 .fenix/runs/archive/ 各晚 run_metrics 行：12-05~12-11 同车道 stall_total 依次 0/300.9/153.6/0/287.0/61.5/370.1 秒。根因评估：provider 侧长尾属外部形态、车道无掌控面；系统性缺口是告警只做单 run 去重留痕、无按车道聚合的复发率跟踪，缓解动作无触发条件。与存量工作关系：todo.md 已有 12-06/12-07/12-09 三条同车道停滞条目，本条为第 4 次进展更新且双指标创新高（12-08/12-10 两晚无停滞或低于告警线故未入账）；活跃区与归档（spec/changes/、spec/archive/）无停滞缓解相关 SPEC。结论：单次代价小但复发率 5/7 晚，符合告警自己写明的「同 provider 持续高频越线」升级前提，缓解评估不应再停留在「观察即可」。
  - 建议：告警建议从「观察即可」升级为触发式：同 lane+provider 7 日内第 2 次越线（12-06 与 12-11 已达成）即立项评估 provider fallback 或上游网关分流；框架侧可先落车道级 7 日 stall 复发率与累计空等分钟的日报聚合字段（AdminMonitor 已有单 run 去重数据，聚合成日汇总即可），同时评估 code-review 车道评审上下文分批（停滞轮 request_bytes 248–319KB 显著偏大）。

### 失误
- **SPEC锁伴生文件泄漏第6天，双实例仍未清理**
  - 自进化：问题成立 / 建议部分合理 / — 不需要
  - 影响：仓库卫生级失误延续第 6 天：SPEC 收尾残留的锁伴生文件一例挂未跟踪持续污染 git status、一例已入库将随归档永久进历史，无功能损失；复发敞口为每个新 SPEC 收尾再泄漏 1 例（活跃区 2 个 SPEC 命中率 2/2）。
  - 证据：git status 唯一未跟踪项仍为 spec/changes/add-evaluation-regression-suite/.tasks.md.lock（0 字节，自 12-05 01:52 起）；git ls-files 第 37 行仍含 spec/changes/build-ablation-eval-harness/.tasks.md.lock（已入库实例）；窗口内 5 笔提交（41eee15/6bc75ab/f49b037/d348269/c0f6935）无一触碰 spec/ 下锁文件。
  - 调查评估：在 SPEC 收尾管道环节暴露，延续 12-06/12-07/12-09/12-10 四条判定的进展更新（第 5 天→第 6 天）。已核实事实：双实例原样在案（git status 与 git ls-files 本次重新回源）。根因维持系统性缺口判定：.fenix/core/fs_utils.py 的 with_file_lock（tasks.md 任务回写等共用的 flock 文件锁机制）锁文件用后不删，叠加 .gitignore 无锁伴生文件规则，非单次手滑。与存量工作关系：昨日条目建议的「专用卫生提交」仍未出现——窗口内 code-fix 批次（d348269，7 条台账）修的全是 evaluation/ 与 data/path2/ 工具缺陷，机制上不含仓库卫生类，「下轮批次顺手修」通道连续 5 天证实不存在；活跃区与归档均无锁卫生相关 SPEC。结论：专用卫生提交是一笔约 5 分钟的确定性动作，代价远低于继续逐日留痕，执行载体必须显式化。
  - 建议：落地一笔专用卫生提交完成两动作：.gitignore 增补 `**/.tasks.md.lock` 规则，并 git rm --cached spec/changes/build-ablation-eval-harness/.tasks.md.lock 把已入库实例移出跟踪；框架侧长期解法（with_file_lock 收尾 finally 清理锁文件，需先评估并发窗口的锁重建竞态）维持既有建议不变。

### 可改进
- **知识audit第8轮同结果空转，悬空锚点悬置约6天**
  - 自进化：问题成立 / 建议部分合理 / — 不需要
  - 影响：知识库锚点巡检连续第 8 轮输出逐字相同结果（修 0 / 转写 0 / 待人工 4 / 过 9）并各落 1 笔提交；4 条锚点悬空（知识页内链接指向不存在目标）待人工条目自 12-04 22:55 起悬置约 6 天；复发敞口为按日节拍每日 1 笔空转提交，直至人工处置或框架侧降噪落地。
  - 证据：spec/knowledge/log.md 尾部 4 行（12-08 00:04、12-09 00:03、12-10 00:01、12-11 00:04）结果行逐字相同；窗口内对应提交 f49b037（12-11 00:04）经 git show 核实仅 log.md +1 行；抽查 metrics-aggregation.md:30 仍引用悬空锚点 evaluation/runs/（实验残留目录，回归套件夹具纪律已明确不得作测试固定依赖）。
  - 调查评估：在知识真相源维护环节暴露，延续 12-06/12-07/12-09/12-10 判定的进展更新（7 轮→8 轮）。已核实事实：第 8 轮留痕与提交逐一在案，同 4 条悬空（swebench-executor.md 的 F2P/P2P、replay-scheduling.md 的 3/4、patient-sandbox.md 的 1/2、metrics-aggregation.md 的 evaluation/runs/）每轮可复现未被修。根因维持：体检循环对零变化结果仍按节拍重复提交留痕、机械可修条目无自动修复通道，属系统性缺口；框架侧改动不在本车道权限内，未落地属预期、空转延续非新增损失形态。与存量工作关系：todo.md 已有 4 条对应悬空待人工条目在案，修复本身不重复立项；活跃区与归档无 audit 降噪相关 SPEC。结论：维持既有判定，本条仅为保持催办可见的进展更新，另建议把「待人工」队列接进升级链以替代逐日提交催办。
  - 建议：维持既有两条：体检结果与上一轮逐字一致时不新增 log 行、不落提交（状态变化才落 commit）；给锚点悬空开自动修复通道。新增一条：将 audit「待人工」队列接入 escalation_chain（告警升级链），悬置超 72 小时自动升 warning，用升级可见性替代每日空转提交的催办方式。

## 2026-12-12

### 浪费
- **code-review车道停滞7日第3次越线，空等约6分钟**
  - 自进化：问题成立 / 建议合理 / ✓ 值得立项 · 处理：待处理 · 删除：是
  - 影响：窗口内两个 run 的 API 停滞（api-stall，对模型服务请求长时间无响应的纯等待段）合计 361.4 秒≈6 分钟——评审 run 235.9 秒占其 372.7 秒墙钟的 63.3%、修复 run 单轮 125.5 秒；全部被成功收尾消化无返工，但 code-review 车道 8 晚累计空等 1408.9 秒≈23.5 分钟、6/8 晚有停滞，本晚是该车道停滞告警线 7 日内第 3 次越线。
  - 证据：告警 7ca427a52bda（run_stall_budget_warning，单 run API 停滞累计越线的 warning 级留痕信号，阈值 stall_total>300 秒或占墙钟>50%）12-12 01:12 命中；两 run 档案回源逐字段一致：code-review-1797008573（本晚例行窗口评审 run）latency_stall_total_seconds=235.897、wallclock=372.68，stall_rounds（停滞轮明细）第 2/8/11 轮分别 65.5/92.3/78.1 秒；code-fix-1797008946（当晚台账修复 run）第 36 轮停滞 125.5 秒、请求体量 483KB；本人重扫 .fenix/runs/archive/ 全部 8 晚评审 run 档案，stall_total 依次 0/300.9/153.6/0/287.0/61.5/370.1/235.9 秒。
  - 调查评估：在夜间例行 code-review→code-fix 车道（评审并修复 12-04 交付的 evaluation 评测工具批）暴露。已核实事实：告警与 run 档案逐字段一致；本晚仅越占比线（235.9<300 秒、63.3%>50%），两 run 均成功收尾。新增关键证据：评审 run 第 2 轮停滞请求仅 42,580 字节（42.6KB），是继 12-09 的 63KB 后第二例小请求停滞——停滞轮请求体量现存跨度 42.6KB–483KB，「大请求上行慢」假说再被削弱但仍无法裁决，因为非停滞轮的请求体量至今不留存（.fenix/core/agent_runner/latency.py mtime 停在 12-05 10:12，停滞明细只记停滞轮），12-07 提出的全轮次体量对照依旧算不出来。根因写形态层：provider（bigmodel.cn/glm-5.3-flash）长尾往返，属外部形态、车道无掌控面。与存量工作关系：框架已有三档停滞机制——本告警（单 run 累计档）、lane_stall_daily_budget（车道×日停滞累计档，30 分钟阈值、info 级纯留痕）、api_round_stall_escalated（单轮>300 秒升级档）——但无一跟踪 7 日复发率；告警自带升级前提「同 provider 持续高频越线」已 7 日内满足 3 次（12-06/12-11/本晚），recommended_action 字段仍逐字是「观察即可」，12-11 条目的触发式升级建议未落地；活跃区 2 SPEC 均 pushed 且不涉车道行为、spec/archive 为空，无重复或已覆盖项。结论：复发率 6/8 晚、触发条件三倍满足，缓解评估不应再停留在观察，本条为该问题第 5 次进展更新。
  - 建议：维持并强化 12-11 建议：框架侧落地车道级 7 日 stall 复发率聚合，命中「同 lane+provider 7 日内第 2 次越线」即把告警 recommended_action 从「观察即可」切换为「立项评估 provider fallback、上游网关分流或评审上下文分批」（本晚已是第 3 次）；同批按 12-07 建议为全部延迟轮（含非停滞轮）留存 request_bytes（请求体量），补齐停滞归因的对照数据面。

### 失误
- **SPEC锁伴生文件泄漏第7天，双实例仍未清理**
  - 自进化：问题成立 / 建议合理 / ✓ 值得立项 · 处理：待处理 · 删除：是
  - 影响：仓库卫生级失误延续第 7 天：SPEC 收尾残留的 0 字节锁伴生文件一例挂未跟踪持续污染 git status（自 12-05 01:52 起）、一例已入库将随 SPEC 归档永久进历史；无功能损失，复发敞口为每个新 SPEC 收尾再泄漏 1 例（活跃区 2 个 SPEC 命中率 2/2）。
  - 证据：git status 唯一未跟踪项仍为 spec/changes/add-evaluation-regression-suite/.tasks.md.lock；git ls-files 仍含 spec/changes/build-ablation-eval-harness/.tasks.md.lock（已入库实例）；窗口内 8 笔提交（当晚 4 笔 code-fix 批次+merge dc9ded2、audit 留痕 f8536fc、自进化回写 50cde58、昨日自省 c75c1cf）无一触碰 spec/ 下锁文件。
  - 调查评估：在 SPEC 收尾管道环节暴露，延续 12-06/12-07/12-09/12-10/12-11 判定的进展更新（第 6 天→第 7 天）。已核实事实：双实例原样在案（git status 与 git ls-files 本次重新回源）。根因维持系统性缺口判定：.fenix/core/fs_utils.py 的 with_file_lock（tasks.md 任务回写等共用的 flock 文件锁机制）锁文件用后不删，叠加 .gitignore 无锁伴生文件规则，非单次手滑。与存量工作关系：本窗口无 SPEC 活动（两 SPEC 均 pushed 终态），当晚 12 条台账全是评测工具代码缺陷，code-fix 车道输入机制上不含仓库卫生条目，「下轮批次顺手修」通道连续 6 天证实不存在；活跃区与归档均无锁卫生相关 SPEC。结论：「搭车修复」预期已被整周证据证伪，执行载体必须显式化为一笔专用提交（约 5 分钟的确定性动作），否则只能继续逐日留痕。
  - 建议：落地一笔专用卫生提交完成两动作：.gitignore 增补 `**/.tasks.md.lock` 规则，并 git rm --cached spec/changes/build-ablation-eval-harness/.tasks.md.lock 把已入库实例移出跟踪；框架侧长期解法（with_file_lock 收尾 finally 清理锁文件，需先评估并发窗口的锁重建竞态）维持既有建议不变。

### 可改进
- **评审修复循环8晚累计$49.69，major首次清零**
  - 自进化：问题成立 / 建议合理 / ✓ 值得立项 · 处理：待处理 · 删除：是
  - 影响：对 12-04 交付的同一批 4 个评测工具文件的夜间评审-修复循环进入第 8 晚：8 晚累计消耗 $49.69（评审 $12.38+修复 $37.31）、产出台账 118 条，本晚又耗 $5.94 修复 12 条；major 级发现第 2 次清零（非连续），但 minor/info 级发现仍触发整批修复（85 轮、+301/-170 行大改写），改写本身构成次夜评审的新素材，循环仍无终止条件。
  - 证据：本晚评审范围 plan-code-review-1797008573.json（当晚评审计划文件）仅为同 4 文件（pin_snapshot/build_sandboxes/run_replay/run_swebench）；评审产物 out-code-review-1797008573.jsonl 记 12 条发现（severity 为台账条目严重级：minor7/info5/major0，major=重大、minor=轻微、info=提示）；fix-progress.json（修复台账进度账本）记 total=12、resolved=12、单 run 85 轮；成本台账 .fenix/cost/code_review_tokens.json 与 code_fix_tokens.json 各 8 run 合计 $12.38/$37.31；run_replay.py 自 12-04 交付（9267c6c）后 9 连晚的全部改动均为逐晚 fix 批次提交（7d2a4a3…0f83a62，git log --follow 全列表核实），本晚再改 +138/-72 行。
  - 调查评估：在夜间 code-review→code-fix 车道（处置 build-ablation-eval-harness 与 add-evaluation-regression-suite 两 SPEC 的共同交付物）暴露。已核实事实（本次逐晚重扫 8 份评审产物，非转引）：台账数按晚 21→22→14→17→15→10→7→12，major 走势 4→2→1→5→1→0→1→0——12-08 条目提出的收敛判据「同一文件集连续 2 晚 0 major 即移出重扫」已出现两个满足点但被 12-11 的 1 个 major 隔断、尚未连续成立；同时「改写→次夜新发现」的自持机制获得铁证：run_replay.py 交付后每一笔提交都是逐晚 fix 批次，本晚 12 条发现全部落在前几晚刚被改写的同 4 文件上。根因：车道无收敛门且 minor/info 无移出或降频机制，12-08 立项建议被自进化判「— 不需要」后未再评估。与存量工作关系：活跃区 2 SPEC 均 pushed 不涉车道行为、spec/archive 为空，无重复或已覆盖项；知识域 ablation-evaluation 七能力页不含车道收敛规则，非已蒸馏既有规则。结论：major 维度在向零收敛（近 4 晚 1/0/1/0）、循环整体未收敛，收敛判据已到可决策点——下一个 0 major 晚出现时即满足「连续 2 晚」，届时应按判据执行而非再议。
  - 建议：落地 12-08 收敛门判据并扩展到 minor 维度：同一文件集连续 2 晚 0 major 即移出全量重扫、改降频抽检；minor/info 按文件降频（如同文件 3 晚内不重复全扫）；评估对单晚 fix 批次改动行数设上限（本晚 +301/-170 的大改写是次夜发现的直接素材）；判据写入车道配置而非口头约定。

- **知识audit第9轮同结果空转，悬空锚点悬置约7天**
  - 自进化：问题成立 / 建议部分合理 / — 不需要
  - 影响：audit 体检（知识库锚点与 lint 的周期巡检）连续第 9 轮输出逐字相同结果（修 0/转写 0/待人工 4/过 9）并各落 1 笔提交，窗口内 1 笔；4 条锚点悬空（知识页内链接指向不存在目标）自 12-04 22:55 悬置约 7 天；复发敞口为按日节拍每日 1 笔空转提交，直至人工处置或框架侧降噪落地。
  - 证据：spec/knowledge/log.md 尾部 5 行（12-08 00:04 至 12-12 00:03）结果行逐字相同；窗口内对应提交 f8536fc（12-12 00:03）经 git show 核实仅 log.md +1 行；同 4 条悬空（swebench-executor.md 的 F2P/P2P、replay-scheduling.md 的 3/4、patient-sandbox.md 的 1/2、metrics-aggregation.md 的 evaluation/runs/）在 todo.md 2026-12-04 节在案未动。
  - 调查评估：在知识真相源维护环节暴露，延续 12-06/12-07/12-09/12-10/12-11 判定的进展更新（第 8 轮→第 9 轮，悬置约 6 天→约 7 天）。已核实事实：第 9 轮留痕与提交逐一在案，同 4 条悬空每轮可复现未被修。根因维持：体检循环对零变化结果仍按节拍重复提交留痕、机械可修条目无自动修复通道，属系统性缺口；降噪、自动修复与「待人工队列接入 escalation_chain（告警升级链）悬置超 72 小时自动升 warning」均属框架侧改动，本项目车道按纪律不自行修改框架代码，未落地属预期、空转延续非新增损失形态。与存量工作关系：todo.md 已有 4 条对应悬空待人工条目在案，修复本身不重复立项；活跃区与归档无 audit 降噪相关 SPEC。结论：维持既有判定，本条仅为保持催办可见的进展更新，无新增建议。
  - 建议：维持既有三条：体检结果与上一轮逐字一致时不新增 log 行、不落提交（状态变化才落 commit）；给锚点悬空开自动修复通道（链接目标语义可确认时自动改写、不可判定才转人工）；将待人工队列接入升级链、悬置超 72 小时自动升 warning。

## 2026-12-13

### 浪费
- **code-review停滞连续第三晚越线，单晚空等约8分钟**
  - 自进化：问题成立 / 建议合理 / — 不需要
  - 影响：窗口内两个 run 的 API 停滞（api-stall，对模型服务请求长时间无响应的纯等待段）合计 494.8 秒≈8.2 分钟——评审 run 停滞 346.0 秒占其 458.8 秒墙钟的 75.4%、修复 run 单轮停滞 148.7 秒；均成功收尾无返工，但 code-review 车道 9 晚累计空等 1755.0 秒≈29.3 分钟、7/9 晚有停滞，越线告警 7 日内第 4 次且近 3 晚连续。
  - 证据：告警 f051e8e5922f（run_stall_budget_warning，单 run API 停滞累计越线的 warning 级留痕信号，阈值 stall_total>300 秒或占墙钟>50%）12-13 01:10 本地命中；两 run 档案回源逐字段一致：code-review-1797094816（本晚例行窗口评审 run）latency_stall_total_seconds=346.045、wallclock 458.8 秒、stall_rounds（停滞轮明细）第 3/8 轮分别 88.1/257.9 秒、请求体量 91.9KB/324.9KB；code-fix-1797095275（当晚台账修复 run）第 44 轮停滞 148.7 秒、请求 432.5KB；逐晚回源 9 份档案 stall_total 依次 0/300.9/153.6/0/287.0/61.5/370.1/235.9/346.0 秒。
  - 调查评估：在夜间例行 code-review→code-fix 车道（评审并修复 12-04 交付的 evaluation 评测工具批）暴露。已核实事实：告警与 run 档案逐字段一致；本晚越双线（346>300 秒、75.4%>50%），越线 7 日内第 4 次（12-06/12-11/12-12/本晚）且近 3 晚连续，告警自带的「同 provider 持续高频越线」升级前提已被 4 倍满足。新增形态证据：本晚评审第 3 轮停滞请求仅 91.9KB（低于既往 97KB 观察线，第三例小请求停滞）、修复 run 432.5KB，停滞轮体量跨度扩至 42.6KB–483KB 跨一个数量级，「大请求上行慢」假说进一步削弱但仍无法裁决——非停滞轮体量至今不留存（.fenix/core/agent_runner/latency.py mtime 停在 12-05 10:12），12-07 提出的全轮次体量对照依旧算不出来。与存量工作关系：本问题第 6 次进展更新；12-12 条目（自进化已判「✓ 值得立项·待处理」）建议的复发率聚合与 recommended_action 切换零落地——本晚告警 recommended_action 字段仍逐字「观察即可」；活跃区 2 SPEC 均 pushed、spec/archive 为空，无重复或已覆盖项。结论：缓解评估连续 3 天停留在观察，待办积压本身已升级为执行缺口（见 improvements），停滞取证数据面与触发式升级是同批次可完成的框架改动。
  - 建议：框架侧一个批次落地两件已批事项：把告警 recommended_action 从「观察即可」切换为触发式（同 lane+provider 7 日内第 2 次越线即建议立项评估 provider fallback、上游网关分流或评审上下文分批，本晚已 4 倍满足）；按 12-07 建议为全部延迟轮（含非停滞轮）留存 request_bytes，补齐停滞归因对照数据面。

- **评审修复循环第9晚再现major，累计$54.51无终止**
  - 自进化：问题成立 / 建议合理 / — 不需要
  - 影响：对 12-04 交付的同一批 4 个评测工具文件的夜间评审-修复循环进入第 9 晚：本晚又耗 $4.82（评审 $1.33+修复 $3.49）修复 8 条台账（major 1+minor 6+info 1，+187/-75 行），9 晚累计 $54.51；major 计数 0→1 交替，「连续 2 晚 0 major 即移出重扫」的收敛判据再次被隔断，循环仍无终止条件。
  - 证据：评审产物 .fenix/code-review/out-code-review-1797094816.jsonl 实测 8 条发现（major 1/minor 6/info 1），修复台账进度账本 .fenix/code-review/fix-progress.json 记 total=8、resolved=8、单 run 73 轮（平均每条 9.1 轮）；成本台账 .fenix/cost/code_review_tokens.json 与 code_fix_tokens.json 各 9 run 合计 $13.71/$40.80，本晚 $1.33/$3.49；major 走势（9 份评审产物逐晚实测）4→2→1→5→1→0→1→0→1；唯一 major 落在 data/path2/pin_snapshot.py（merge 提交过滤正则的可选段会把前缀兄弟 spec 的 merge 提交并入本 spec）——正是 12-08 条目指认的零测试覆盖三脚本之一。
  - 调查评估：在夜间 code-review→code-fix 车道（处置 build-ablation-eval-harness 与 add-evaluation-regression-suite 两 SPEC 的共同交付物）暴露。已核实事实：台账计数、成本、major 走势均为本晚产物与档案实测（非转引）；「0→1 交替」已第二次出现隔断（12-11 的 1 major 隔断过一次，本晚 1 major 又隔断 12-12 的 0）。与存量工作关系：12-08 立项的收敛门判据与 12-12 的 minor 降频建议均被自进化判「值得立项·待处理」后零落地；12-08「data/path2 三脚本零测试覆盖」条目再次被现实化——9 晚中第 2 个 major 落在该脚本上（12-08 晚曾有 2 个），补最小契约测试的建议同批待处理。结论：major 在 0/1 低位震荡说明缺陷存量未清零且每夜 fix 批次改写持续产出新发现素材，收敛判据已批未办，本条为该问题第 3 次进展更新，落地建议不变。
  - 建议：落地 12-08/12-12 已批建议：同一文件集连续 2 晚 0 major 即移出全量重扫、改降频抽检；minor/info 按文件降频；判据写入车道配置而非口头约定；同批给 data/path2 三脚本补最小黑盒契约用例（9 晚中 2 晚的 major 均落在其上）。

### 失误
- **评审批次计划写空数组，覆盖对账防线被静默旁路**
  - 自进化：问题部分成立 / 建议部分合理 / — 不需要
  - 影响：本晚评审 run 的批次计划文件被写成空数组，收尾的「计划缺批」对账对空数组静默通过、无任何留痕——计划与实际覆盖的缺口检测（核对声明批次与实际扫描文件）被旁路一次；当晚无实际损失（评审实际全覆盖 4 文件），复发敞口是未来某晚真漏扫文件时对账同样不报警，缺陷潜伏面回到告警不可见的状态。
  - 证据：run 档案 .fenix/runs/archive/code-review-1797094816.jsonl 记录审查 agent 有意写入：thinking 明言「The manifest contains 4 files. First write the batch plan atomically」，随后第一条命令即 printf '[]\n' > plan-code-review-1797094816.json，收尾自述「全自审未派子代理（批次计划 = 空数组）」；对账源码 .fenix/core/agent_runner/maintenance_runs.py:3710/:3744 只拦「缺失/损坏/非列表形态」三种，空列表是合法形态、循环体不执行、零告警；对照前两晚同型 run（plan-code-review-1796922174.json、plan-code-review-1797008573.json）同为全自审却写的是 b1 批次 4 文件清单。另核实 agent 收尾自述「发现 7 条（minor 5）」与产物实数 8 条（minor 6）不符，收尾陈述未与产物回读对账。
  - 调查评估：在夜间例行 code-review 车道暴露。已核实事实（证据链完整）：空数组是 agent 的有意选择而非生成失败（thinking、命令、收尾自述三方一致）；对账函数对空数组的静默旁路是源码可证的确定性缺口（合法 JSON 列表形态绕过全部三种拦截，maintenance_runs.py:3744 之后无空数组分支）。归因边界：为何本晚改用空数组而前两晚写 b1 批次——「agent 对批次语义理解波动」与「prompt/模板对写法无硬约束」两假说并存，证据不足以裁决，不强行归因；框架侧空数组无校验是可证实的缺口。与存量工作关系：批次对账机制此前已三次加固「缺失/损坏/编码」留痕口径（源码注释引用台账条目 dfbac522bb7d、430e09ae7421 等），空数组是第 4 种形态未被覆盖；活跃区与归档无相关 SPEC。结论：轻量但真实的防线旁路，属「agent 自声明文件无格式约束 + 框架校验留白」双重缺口，一行校验即可闭合，可并入下轮框架侧小改动。
  - 建议：对账函数把空数组视同「计划缺失」落 WARNING 留痕（一处分支即可）；同时在 code-review prompt 的批次计划声明段加硬约束示例（全自审也须写单批次文件清单，禁止空数组），消除 agent 侧写法漂移；顺带给审查 agent 的收尾统计加一条「以产物回读为准」的约束。

- **SPEC锁伴生文件泄漏第8天，已批待办一天零落地**
  - 自进化：问题成立 / 建议合理 / ✓ 值得立项 · 处理：待处理 · 删除：是
  - 影响：仓库卫生级失误延续第 8 天：SPEC 收尾残留的 0 字节锁伴生文件一例挂未跟踪持续污染 git status（自 12-05 01:52 起）、一例已入库将随 SPEC 归档永久进历史；无功能损失，复发敞口为每个新 SPEC 收尾再泄漏 1 例（活跃区 2 SPEC 命中率 2/2）；新增维度：该条目已被自进化判「值得立项·待处理」，落地载体仍连续 8 天未出现。
  - 证据：git status 唯一未跟踪项仍为 spec/changes/add-evaluation-regression-suite/.tasks.md.lock；git ls-files 仍含 spec/changes/build-ablation-eval-harness/.tasks.md.lock（已入库实例）；.gitignore 无任何 lock 规则（本次 grep 复核）；窗口内 6 笔提交（code-fix 批次 ed9ca99+merge cf3e3cd、audit 留痕 d5c6e7a、自进化回写 13252ab/aade235、前日自省 4950144）无一触碰 spec/ 下锁文件；13252ab（12-12 02:51 自进化判定回写）给本条加注「✓ 值得立项 · 处理：待处理 · 删除：否」。
  - 调查评估：在 SPEC 收尾管道环节暴露，延续 12-06/12-07/12-09/12-10/12-11/12-12 判定的进展更新（第 7 天→第 8 天）。已核实事实：双实例原样在案（本次重新回源 git status 与 git ls-files）。根因维持系统性缺口判定：.fenix/core/fs_utils.py 的 with_file_lock（tasks.md 任务回写等共用的 flock 文件锁机制）锁文件用后不删，叠加 .gitignore 无锁伴生文件规则，非单次手滑。与存量工作关系：本窗口 8 条台账全是评测工具缺陷，code-fix 车道输入机制上不含仓库卫生条目，「下轮批次顺手修」通道连续 7 天证实不存在；自进化判定升级为「值得立项·待处理」后落地载体仍未出现。结论：判定已到位、执行持续缺位，「批而不办」成为新的瓶颈形态，执行通道问题在 improvements 条目统一处理。
  - 建议：落地一笔专用卫生提交完成两动作：.gitignore 增补 `**/.tasks.md.lock` 规则，并 git rm --cached spec/changes/build-ablation-eval-harness/.tasks.md.lock 把已入库实例移出跟踪；框架侧长期解法（with_file_lock 收尾 finally 清理锁文件，需先评估并发窗口的锁重建竞态）维持既有建议不变。

### 可改进
- **自进化判「值得立项」条目无执行载体，三条已批待办积压**
  - 自进化：问题成立 / 建议合理 / ✓ 值得立项 · 处理：待处理 · 删除：是
  - 影响：复发敞口：自进化判定升级为「✓ 值得立项 · 处理：待处理」的条目没有任何后续执行通道，只能靠次日自省逐日重述维持可见性——12-12 晚一次回写即产生 3 条已批待办（停滞缓解、锁卫生提交、评审收敛门），24 小时后零落地；参照同构的 audit「待人工」队列实测（4 条悬置约 8 天），敞口的单次代价是每条每天 1 次重述留痕加无界延迟。
  - 证据：13252ab（12-12 02:51 自进化判定回写提交）给 12-12 节 3 条加注「✓ 值得立项 · 处理：待处理 · 删除：否」（code-review 停滞缓解、SPEC 锁卫生提交、评审收敛门）；24 小时后逐项核查零落地：停滞告警 f051e8e5922f 的 recommended_action 仍逐字「观察即可」、latency.py mtime 停在 12-05 10:12、.gitignore 无 lock 规则且双锁实例原样、车道收敛门无任何配置痕迹（grep 无命中）；同构的 audit「待人工」4 条悬置自 12-04 22:55 约 8 天未处置（12-13 00:02 第 10 轮同结果留痕 d5c6e7a）。
  - 调查评估：在自进化回写与日省闭环衔接环节暴露（框架机制问题，非本窗口 run 失误）。已核实事实：三项已批待办逐项核查零落地（上述证据均为本次只读复核）。根因：自进化判定只回写 todo.md 标注，判定产物未接入任何执行队列——不生成 SPEC 草案、不进 STATE 派单、不进升级链，「待处理」状态无触发器、无超时升级，与 audit 待人工队列的悬空问题同构。与存量工作关系：活跃区（build-ablation-eval-harness、add-evaluation-regression-suite 均 pushed）与归档均无此类机制 SPEC；12-11 条目已建议把 audit 待人工队列接入 escalation_chain（告警升级链）悬置超 72 小时自动升 warning，思路可直接复用于自进化待办。结论：这是把停滞缓解、锁卫生、收敛门三个已批立项建议从「逐日重述」推向「一次性落地」的杠杆点，值得框架侧小型立项。
  - 建议：框架侧立项「自进化待办执行通道」：判「值得立项」的条目自动生成 SPEC 草案入 drafted 区（人工门槛不变，只省起草），或至少注册进升级链、悬置超 72 小时自动升 warning；同批把 audit「待人工」队列按 12-11 建议一并接入 escalation_chain。

- **知识audit第10轮同结果空转，悬空锚点悬置约8天**
  - 自进化：问题成立 / 建议部分合理 / ✓ 值得立项 · 处理：待处理 · 删除：是
  - 影响：audit 体检（知识库锚点与 lint 的周期巡检）连续第 10 轮输出逐字相同结果（修 0/转写 0/待人工 4/过 9）并各落 1 笔提交，窗口内 1 笔；4 条锚点悬空（知识页内链接指向不存在目标）自 12-04 22:55 悬置约 8 天；复发敞口为按日节拍每日 1 笔空转提交，直至人工处置或降噪落地。
  - 证据：spec/knowledge/log.md 尾部 3 行（12-11 00:04、12-12 00:03、12-13 00:02）结果行逐字相同；窗口内对应提交 d5c6e7a（12-13 00:02）经 git show 核实仅 log.md +1 行；同 4 条悬空（swebench-executor.md 的 F2P/P2P、replay-scheduling.md 的 3/4、patient-sandbox.md 的 1/2、metrics-aggregation.md 的 evaluation/runs/）在 todo.md 2026-12-04 节在案未动。
  - 调查评估：在知识真相源维护环节暴露，延续 12-06 至 12-12 六条判定的进展更新（第 9 轮→第 10 轮，悬置约 7 天→约 8 天）。已核实事实：第 10 轮留痕与提交逐一在案，同 4 条悬空每轮可复现未被修。根因维持：体检循环对零变化结果仍按节拍重复提交留痕、机械可修条目无自动修复通道，属系统性缺口；降噪、自动修复与「待人工队列接入升级链悬置超 72 小时自动升 warning」均属框架侧改动，本项目车道按纪律不自行修改框架代码，未落地属预期、空转延续非新增损失形态。与存量工作关系：todo.md 已有 4 条对应悬空待人工条目在案，修复本身不重复立项；活跃区与归档无 audit 降噪相关 SPEC。结论：维持既有判定，本条仅为保持催办可见的进展更新，本日新增的关联事实是自进化待办同样「批而不办」（见 improvements 第 1 条），两类悬空可共用同一条执行通道解决。
  - 建议：维持既有三条：体检结果与上一轮逐字一致时不新增 log 行、不落提交（状态变化才落 commit）；给锚点悬空开自动修复通道（链接目标语义可确认时自动改写、不可判定才转人工）；将待人工队列接入升级链、悬置超 72 小时自动升 warning（可与自进化待办通道同批立项）。

## 2026-12-14

### 浪费
- **code-review停滞第4晚连续越线，10晚空等36分钟**
  - 自进化：问题成立 / 建议部分合理 / — 不需要
  - 影响：本晚例行评审 run 的 551 秒墙钟里 421.6 秒（76.5%）是对模型服务纯等待的 API 停滞（api-stall，即请求发出后长时间无响应的往返段），约 7 分钟空等；code-review 车道 10 晚累计停滞 2176.6 秒≈36.3 分钟、8/10 晚有停滞，越线告警 8 日内第 5 次且近 4 晚连续；无返工损失，复发敞口为同类评审 run 单次约 5-7 分钟纯等待。
  - 证据：告警（run_stall_budget_warning，单 run 停滞累计越线的 warning 级留痕信号，阈值 stall_total>300 秒或占墙钟>50%）在 run 结束后 1 分钟内落库；run 档案 .fenix/runs/archive/code-review-1797181445.jsonl 终态 run_metrics 行实测 stall_details（停滞轮明细）4 轮——第 2/5/7/9 轮分别 67.2/121.7/98.8/133.9 秒、请求体量（request_bytes）46.0/137.8/250.5/373.2KB，p90 122.9 秒对比中位数 24.1 秒；同晚修复 run code-fix-1797181996（对 15 条台账的修复 run）59 个 API 往返停滞为 0、最长 35.9 秒；累计序列（12-13 条目已回源的 9 晚 0/300.9/153.6/0/287.0/61.5/370.1/235.9/346.0 秒 + 本日 421.6 秒）合计 2176.6 秒。
  - 调查评估：在夜间例行 code-review→code-fix 车道（评审并修复 12-04 交付的 evaluation 评测工具批）暴露。已核实事实：停滞数字、停滞轮清单、请求体量均本次回源 run 档案，与告警 evidence 逐字段一致；本问题第 7 次进展更新。新增形态证据有三：①本 run 4 个停滞轮的请求体量随轮次单调递增（46→138→251→373KB），与上下文逐轮累积的方向一致，是 10 晚以来最强的「上下文累积→请求膨胀→往返变慢」形态证据；②46.0KB 是第 4 例低于 100KB 的小请求停滞（继 12-09 63KB、12-13 91.9KB 后），继续削弱「大请求上行慢」单因解释；③同车道同 provider 同夜两 run 一个停滞 76.5%、一个为 0，说明停滞高度不均匀、非车道固有。归因边界：非停滞轮请求体量至今不留存（延迟观测模块 .fenix/core/agent_runner/latency.py mtime 仍停在 12-05 10:12，本次 ls 核实），「上下文膨胀致上行慢」与「provider 服务端长尾」两假说仍无法裁决，结论只写形态层。与存量工作关系：12-12 已批「✓ 值得立项·待处理」的触发式升级建议零落地——本晚告警 recommended_action（告警自带的建议动作字段）仍逐字「观察即可」（本次 grep 核实）；活跃区 2 SPEC 均 pushed、归档无相关 SPEC，无重复立项。结论：缓解动作连续 3 天以上零落地，本问题已从「观测项」升级为「已批待办的执行缺口」（见 improvements 第 1 条）。
  - 建议：维持已批两项不改口、不另立新案：把告警 recommended_action 从「观察即可」切换为触发式（同车道+provider 7 日内第 2 次越线即建议评估 provider fallback、上游网关分流或评审上下文分批，现 5 次越线已 2.5 倍满足）；按 12-07 建议为全部延迟轮（含非停滞轮）留存 request_bytes——本 run 停滞轮体量单调递增的新形态使该对照实验判别力更强，落地后一晚数据即可在两根因假说间裁决。

- **评审修复循环第10晚台账反弹15条，累计$58.98无终止**
  - 自进化：问题成立 / 建议合理 / ✓ 值得立项 · 处理：待处理 · 删除：是
  - 影响：对 12-04 交付的同一批 4 个评测工具文件的夜间评审-修复循环进入第 10 晚：本晚耗 $4.47（评审 $1.32+修复 $3.15），10 晚累计 $58.98（评审 $15.03+修复 $43.95）；台账发现数从上晚 8 条反弹到 15 条（+87.5%，并列历史第三高），major（重大级发现）首次连续两晚非零，「连续 2 晚 0 major 即移出重扫」的收敛判据在 10 晚中 0 次满足，循环无终止条件。
  - 证据：评审产物 .fenix/code-review/out-code-review-1797181445.jsonl 实测 15 条发现（major 1/minor 12/info 2，即重大 1 条、轻微 12 条、提示 2 条），文件分布 run_swebench 6 条、build_sandboxes 4 条、run_replay 3 条、pin_snapshot 2 条；修复台账进度账本 .fenix/code-review/fix-progress.json 记 total=15、resolved=15、单 run 82 轮、平均每条 5.5 轮；成本台账 .fenix/cost/code_review_tokens.json 与 code_fix_tokens.json 各 10 run 合计 $15.03/$43.95；台账数走势 21→22→14→17→15→10→7→12→8→15，major 走势 4→2→1→5→1→0→1→0→1→1（10 份评审产物逐晚实测）；本晚唯一 major 落 evaluation/run_swebench.py——代理配置只在 clone 调用期生效，缓存裸仓的按需 blob 拉取不走代理，仅代理环境下检出必然失败。
  - 调查评估：在夜间 code-review→code-fix 循环车道（处置 build-ablation-eval-harness 与 add-evaluation-regression-suite 两 SPEC 的共同交付物）暴露，本问题第 4 次进展更新。已核实事实：15 条发现、成本、双走势均为本晚产物与台账实测（非转引）。「改写→次夜新发现」的自持机制继续成立：上晚 fix 批次 +187/-75 行改写对应本晚 15 条新发现全部落在同 4 文件；major 首次连续两晚非零（12-13 的 pin_snapshot 1 条 + 本晚 run_swebench 1 条），收敛判据满足条件被进一步推远。与存量工作关系：12-08 提出并经 12-12 自进化判「✓ 值得立项·待处理」的收敛门与 minor 降频建议至本晚零落地（车道配置 grep 无命中）；12-08「三脚本零测试覆盖」条目继续现实化——10 晚 major 已有 3 晚落在无测试覆盖的交付面上。结论：循环进入第 10 晚无任何衰减迹象（成本线性上涨、台账反弹、major 低位震荡不清零），已批收敛门落地是唯一出口，本条不为重复立项、只为把第 10 晚数据补进判据的决策依据。
  - 建议：落地已批收敛门并写入车道配置（非口头约定）：同一文件集连续 2 晚 0 major 即移出全量重扫、改降频抽检；minor/info 按文件降频（如同文件 3 晚内不重复全扫）；同批评估对单晚 fix 批次改动行数设上限（本晚 15 条全是上晚改写的直接衍生，切断改写规模即可切断自持链），并延续 12-13 建议给交付评测工具面补最小黑盒契约用例。

### 失误
- **评审收尾自述统计两晚连续失真，回读对账约束未落地**
  - 自进化：问题成立 / 建议合理 / — 不需要
  - 影响：本晚评审 run 收尾自述「合计 15 条发现：1 major / 9 minor / 2 info」——分布加总 12 与自述总数 15 自相矛盾（产物实测 minor 12 条），这是收尾统计连续第二晚失真且换了失真形态（上晚总数错、本晚分布内部矛盾）；无功能损失（台账按产物落库），复发敞口是收尾自述作为人工审计入口持续误导复核方向。
  - 证据：run 档案 .fenix/runs/archive/code-review-1797181445.jsonl 收尾文本原句（引用自 message.content）：「4 files reviewed …合计 15 条发现：1 major / 9 minor / 2 info，各文件行均含空或非空 findings 且已通过 JSON 解析校验」；产物 out-code-review-1797181445.jsonl 本次实测 major 1/minor 12/info 2；对照上晚同型失真（12-13 条目核实：自述 7 条 vs 产物 8 条）；约束类建议（收尾统计以产物回读为准）在 prompt 构造模块 .fenix/core/agent_runner/prompt_builder.py grep 零命中、未落地。
  - 调查评估：在夜间例行 code-review 车道暴露，是 12-13 失误条目「收尾统计未与产物回读对账」的复发确认。已核实事实：收尾文本与产物本次回读，1+9+2=12≠15 为文本内部矛盾、无需外部基准即可判定失真。形态升级：两晚两种失真形态（总数错、分布加总错）说明这不是偶发笔误，而是「凭记忆写统计、无回读校验」的系统性习惯，且 agent 同时声称「已通过 JSON 解析校验」——校验的是产物合法性而非自述一致性。归因边界：为何两晚错在不同字段，「模型统计幻觉」与「prompt 无对账要求」两假说并存，证据不足以裁决，但后者可从源码证实（prompt_builder.py 无任何收尾统计约束）。与存量工作关系：12-13 失误条目的三个修复动作（对账函数把空数组视同计划缺失落 WARNING、批次计划声明段加硬约束、收尾统计回读约束）经本次 grep maintenance_runs.py 与 prompt_builder.py 核实均未落地；本晚批次计划恰好写了正常 b1 清单（空数组失误未复发）属 agent 写法波动而非防线生效——对账源码对空数组 `[]` 仍静默通过（合法列表形态、循环不执行）。结论：轻量但连续复发，防线缺口是源码可证的确定性留白，三个动作一行到几行即可闭合，可并入一个框架侧小批次。
  - 建议：框架侧一个小批次落地 12-13 全部三个动作外加本日新增项：对账函数空数组视同「计划缺失」落 WARNING（一处分支）；批次计划声明段加硬约束示例（全自审也须写单批次文件清单）；收尾统计加「以产物回读为准」约束，并在收尾对账处自动校验自述分布与产物实测的一致性、不符落 WARNING 留痕。

- **SPEC锁伴生文件泄漏第9天，已批卫生提交两天零落地**
  - 自进化：问题成立 / 建议合理 / — 不需要
  - 影响：仓库卫生级失误延续第 9 天：SPEC 收尾残留的 0 字节锁伴生文件（.tasks.md.lock，任务回写时 flock 文件锁机制用后不删的伴生文件）一例挂未跟踪持续污染 git status（自 12-05 01:52 起）、一例已入库将随 SPEC 归档永久进历史；无功能损失，复发敞口为每个新 SPEC 收尾再泄漏 1 例（活跃区 2 SPEC 命中率 2/2）；自进化判「值得立项·待处理」后连续第 2 天零落地。
  - 证据：git status 本次回源：唯一未跟踪项仍为 spec/changes/add-evaluation-regression-suite/.tasks.md.lock（mtime 12-05 01:52）；git ls-files 仍含 spec/changes/build-ablation-eval-harness/.tasks.md.lock（已入库实例）；窗口内 8 笔提交（4 笔 code-fix 批次 04c7a41/ae8a026/1dad890/db0921e + merge 7203938、audit 留痕 50a1c3a、自进化回写 5ed57db、前日自省 26f07e3 的后续窗口笔）无一触碰 spec/ 下锁文件；.gitignore 无任何 lock 规则（本次 grep 复核）。
  - 调查评估：在 SPEC 收尾管道环节暴露，延续 12-06 至 12-13 八条判定的进展更新（第 8 天→第 9 天）。已核实事实：双实例、.gitignore、窗口提交清单均本次只读回源。根因维持系统性缺口判定：.fenix/core/fs_utils.py 的 with_file_lock（tasks.md 任务回写等共用的 flock 文件锁机制）锁文件用后不删，叠加 .gitignore 无锁伴生规则，非单次手滑。与存量工作关系：本条已批「✓ 值得立项·待处理」（13252ab 加注），修复是约 5 分钟的确定性动作（.gitignore 增补 `**/.tasks.md.lock` + git rm --cached 已入库实例），落地载体缺失与 improvements 第 1 条同源，本日不再展开；长期解法（with_file_lock 收尾 finally 清理，需先评估锁重建竞态）维持既有建议。结论：「搭车修复」预期已被 9 天证据证伪，只待执行载体出现，本条为保持催办可见的进展留痕。
  - 建议：维持已批方案不变：落地一笔专用卫生提交完成 .gitignore 增补 `**/.tasks.md.lock` 与 git rm --cached spec/changes/build-ablation-eval-harness/.tasks.md.lock 两动作；框架侧长期解法（with_file_lock 收尾 finally 清理锁文件，先评估并发窗口锁重建竞态）随自进化执行通道立项一并处理。

### 可改进
- **自进化已批待办积压48小时零落地，执行通道仍缺失**
  - 自进化：问题成立 / 建议部分合理 / — 不需要
  - 影响：自进化（对日省条目做「问题是否成立/建议是否合理/是否值得立项」判定的周期机制）12-12 判「✓ 值得立项·待处理」的 3 条（停滞缓解切换、锁卫生提交、评审收敛门）48 小时零落地，每条每天靠日省重述维持可见性；参照同构的 audit 待人工队列实测（4 条悬置 10 天），敞口单次代价为每条每天 1 次重述加无界落地延迟。
  - 证据：逐项本次只读复核：停滞告警 recommended_action 字段仍逐字「观察即可」（grep admin_alerts.json）；全轮次体量留存未落地（latency.py mtime 12-05 10:12）；.gitignore 无 lock 规则且双锁实例原样（git status/git ls-files）；车道收敛门无任何配置痕迹；5ed57db（12-13 03:45 自进化回写提交）给 12-13 两条新判定均「— 不需要」，即已批 3 条无人认领的同时新判定继续产出；.fenix/core/evolution.py grep 确认无「值得立项→SPEC 草案/升级链」的连接代码。
  - 调查评估：在自进化回写与日省闭环衔接环节暴露（框架机制缺口，非本窗口 run 失误），是 12-13 improvements 第 1 条的进展更新（24 小时→48 小时）。已核实事实：三项已批待办与通道缺失均为本次重新回源。根因维持：自进化判定只回写 todo.md 标注，判定产物未接入任何执行队列——不生成 SPEC 草案、不进 STATE 派单、不进 escalation_chain（告警升级链），「待处理」状态无触发器、无超时升级。本日新增事实是 12-13 两条新判定均「不需要」：说明积压不是判定泛滥造成的，而是通道缺失让「该办的 3 件」与「不该办的件」一起滞留在同一文件里。与存量工作关系：活跃区 2 SPEC 均 pushed、归档为空，无重复或已覆盖项；12-11 已建议 audit 待人工队列接入升级链，与本通道同构可并案。结论：杠杆点判定不变，48 小时数据进一步支撑框架侧小型立项，本条无新增建议、只为更新积压时长。
  - 建议：维持 12-13 建议并推动落地：框架侧立项「自进化待办执行通道」——判「值得立项」的条目自动生成 SPEC 草案入 drafted 区（SPEC 草案区，人工门槛不变只省起草），或至少注册进升级链、悬置超 72 小时自动升 warning；audit「待人工」队列按 12-11 建议同批接入 escalation_chain。

- **知识audit第11轮同结果空转，悬空锚点悬置第10天**
  - 自进化：问题成立 / 建议部分合理 / — 不需要
  - 影响：audit 体检（知识库锚点与 lint 的周期巡检）连续第 11 轮输出逐字相同结果（修 0/转写 0/待人工 4/过 9）并各落 1 笔提交，窗口内 1 笔；4 条锚点悬空（知识页内链接指向不存在目标的待人工条目）自 12-04 22:55 悬置约 10 天；复发敞口为按日节拍每日 1 笔空转提交，直至人工处置或降噪落地。
  - 证据：spec/knowledge/log.md 尾部 4 行（12-11 00:04、12-12 00:03、12-13 00:02、12-14 00:01）结果行逐字相同；窗口内对应提交 50a1c3a（12-14 00:01）经 git show 核实仅 log.md +1 行；同 4 条悬空（swebench-executor.md 的 F2P/P2P、replay-scheduling.md 的 3/4、patient-sandbox.md 的 1/2、metrics-aggregation.md 的 evaluation/runs/）在 todo.md 2026-12-04 节在案未动。
  - 调查评估：在知识真相源维护环节暴露，延续 12-06 至 12-13 七条判定的进展更新（第 10 轮→第 11 轮，悬置约 8 天→约 10 天）。已核实事实：第 11 轮留痕与提交本次回源，同 4 条悬空每轮可复现未被修。根因维持：体检循环对零变化结果仍按节拍重复提交留痕、机械可修条目无自动修复通道，属系统性缺口；降噪、自动修复与「待人工队列接入升级链悬置超 72 小时自动升 warning」均属框架侧改动，本项目车道按纪律不自行修改框架代码，未落地属预期、空转延续非新增损失形态。与存量工作关系：todo.md 已有 4 条对应悬空条目，修复本身不重复立项；12-13 已把 audit 待人工队列与自进化待办通道并案（共用一条执行通道，见 improvements 第 1 条）。结论：维持既有判定，本条仅为保持催办可见的进展更新，无新增建议。
  - 建议：维持既有三条：体检结果与上一轮逐字一致时不新增 log 行、不落提交（状态变化才落 commit）；给锚点悬空开自动修复通道（链接目标语义可确认时自动改写、不可判定才转人工）；将待人工队列接入升级链、悬置超 72 小时自动升 warning（与自进化待办通道同批立项）。

## 2026-12-15

- 自上次自省以来无 SPEC 活动，跳过自省。

## 2026-12-16

- 自上次自省以来无 SPEC 活动，跳过自省。

## 2026-12-17

- 自上次自省以来无 SPEC 活动，跳过自省。

## 2026-12-18

- 自上次自省以来无 SPEC 活动，跳过自省。

## 2026-12-19

- 自上次自省以来无 SPEC 活动，跳过自省。

## 2026-12-20

- 自上次自省以来无 SPEC 活动，跳过自省。

## 2026-12-21

- 自上次自省以来无 SPEC 活动，跳过自省。

## 2026-12-22

- 自上次自省以来无 SPEC 活动，跳过自省。

## 2026-12-23

- 自上次自省以来无 SPEC 活动，跳过自省。

## 2026-12-24

- 自上次自省以来无 SPEC 活动，跳过自省。

## 2026-12-25

- 自上次自省以来无 SPEC 活动，跳过自省。

## 2026-12-26

- 自上次自省以来无 SPEC 活动，跳过自省。

## 2026-12-27

- 自上次自省以来无 SPEC 活动，跳过自省。

## 2026-12-28

- 自上次自省以来无 SPEC 活动，跳过自省。

## 2026-12-29

- 自上次自省以来无 SPEC 活动，跳过自省。

## 2026-12-30

- 自上次自省以来无 SPEC 活动，跳过自省。

## 2026-12-31

- 自上次自省以来无 SPEC 活动，跳过自省。

## 2027-01-01

### 浪费
- **敏感度批次 5 条 run 连败，实现预算只剩 1 次**
  - 自进化：问题成立 / 建议部分合理 / — 不需要
  - 影响：评测集灵敏度与特异性批次 SPEC（run-meta-eval-sensitivity-batch）窗口内 5 条实现 run 全部失败：批次墙钟窗 3 小时 35 分（run_metrics 的 duration_seconds=12907.9s，为 implementer 组中位 1560.1s 的 8.3 倍）连烧 3 次；SPEC 至今停在 implementing、11 个任务全部未勾，impl_run_budget（每 SPEC 允许的实现 run 轮数，本项目配置 4 次）已记用 3 次，只剩最后 1 次重试额度，距预算耗尽一步之遥；全臂 134 格中仅 5 格拿到真实执行数据。
  - 证据：失败样本 run-meta-…-1798719337-a1/a2 与 1798726336-a1 同报「Max turns (600) reached — turn extension budget exhausted (2/2) | remaining_tasks=11」（600 轮上限、两轮扩轮耗尽、剩 11 任务）；1798726336-a2/a3 报「Exit code: -9」（SIGKILL，进程被强杀信号）且三连 run 的 duration_seconds 同为 12907.943s（同一墙钟窗孪生终止）；STATE.md 记 _impl_run_budget_used=3、error=实现者申报未完成（status=partial）：4.1、_cost_usd=$2.35、_tokens_in=123 万；窗口末第 4 轮尝试 run-meta-…-1798739245-a1 在跑（runs 统计「在跑/无终态： 1」）。
  - 调查评估：在执行 run-meta-eval-sensitivity-batch SPEC 任务 4.1（运行 $300–400 预算的全臂批次）时暴露。已核实：两个失败批次分支（fenix/run-meta-eval-sensitivity-batch-1798719337 与 -1798726336）各有 8–10 个实质提交（臂 patch/预注册/运行器/测试/报告），失败前并非空转，且批次账本快照使第 4 轮能收编遗产分支续做（salvage 提交 5d771c9）；SPEC 级 _impl_diagnosis 自述根因为「bigmodel API 限流饥饿（并发 ≥3 路触发 provider 4xx 冷却 → daemon 重派循环夭折）」叠加单 run 时间预算约束。a2/a3 的 SIGKILL 来源证据不足，只能写形态层：三连 run 同墙钟窗终止、kill 发起方（编排收尾清理 / OOM / 人工）未记录、多假说并存，不据其下单一根因结论。与存量工作关系：账本快照与断点续做是本 run 内已生效的自救机制，但「单 run 轮预算 vs 批次格数」的匹配没有任何派单前约束。结论：主要损失是小时级墙钟与 3/4 实现预算的消耗，批次拆分粒度需要预检机制。
  - 建议：立项「批次型任务派单预检」：SPEC 任务含 ≥100 格批量运行时，实现 run 派单前按轮上限与格数估算所需轮数，超限自动拆分为多 run 或强制实现者先落账本断点再分批；同时给 run_metrics 增记 kill 发起方（SIGKILL 来源进程），使 Exit code -9 可归因。

- **28 件丢弃/空 run 缺逐件原因分布，无法审计**
  - 自进化：问题部分成立 / 建议合理 / — 不需要
  - 影响：窗口内 158 个 run 中 28 件（17.7%）落入「丢弃/空」终态（run 结果为空或不可用而弃置的终态分类），数量是失败 run（9 件）的 3 倍，但日志与聚合层面找不齐它们的逐件丢弃原因——可回收样本仅 4 条，17.7% 的浪费规模只能看到冰山一角，无法评估是否需要治理。
  - 证据：数据摘要 runs 统计记「丢弃/空： 28」；fenix-harness.log 窗口内「并行出题未产出可用场景 'add-eval-observability-report'（status=discarded）— 按既有串行出题路径执行」共 4 条，集中于 2026-12-31T08:47–08:57Z，与验证阻塞窗（07:48–08:49Z，见失误条第 1 条）同窗；该日志（覆盖自 2026-12-04）此关键词全史亦仅 15 条。
  - 调查评估：在处置 add-eval-observability-report 的出题（为验证生成场景条目的步骤）时暴露。已核实：4 条 status=discarded 记录的时间窗与 prepare 门阻塞窗重合，提示至少这批丢弃是「应用不可达 → 并行出题产物不可用 → 弃置并回退串行重出」的下游重复劳动；其余 24 件的终态与原因在可达证据（harness 日志、数据摘要聚合行）中无逐件记录，未核实，不做占比推断。根因评估：丢弃本身有设计好的串行回退（非纯空转），真正的缺口是可观测性——run 终态聚合只有计数、没有丢弃原因分布，使占比 17.7% 的终态类无法审计。与存量关系：消融评测域已有 runs 归档与跨批索引（evaluation/reports 链），但 daemon run 层丢弃件不落归因字段，两者不重复。结论：先补观测面，再谈治理立项。
  - 建议：给 run 终态记账增加「丢弃原因分布」汇总行（按丢弃原因分组计数并附样本 run_id），随数据摘要第 2 节注入每日自省；回源后再评估丢弃件是否需要主动治理。

### 失误
- **验证契约语法门扫入沙箱悬空软链，5 spec 阻塞 61 分钟**
  - 自进化：问题成立 / 建议部分合理 / — 不需要
  - 影响：验证契约 prepare 门（spec 进入验证前先跑的机械准备检查，定义在 .fenix/verify.yaml）把 evaluation/ 全树按文件名扫入 ast.parse 语法检查，撞上患者沙箱（消融评测的患者隔离环境，运行时产物不入库）内指向已清空 _surgeon/baseline/ 轨道的 60 条悬空 .py 软链，read_text 抛 FileNotFoundError 使该门对任何 spec 必然失败：5 个 spec 的验证被阻塞 61 分钟（07:48–08:49Z），期间 35 轮 fail-fast（本轮场景执行数=0 的快速失败）与 4 条出题丢弃，直到当日 16:52 CST 契约修复才解封；所幸 5 个 spec 晚间全部走到 pushed，无交付损失。
  - 证据：报错原文「FileNotFoundError: 'evaluation/sandboxes/add-code-review-agent-and-quality-tab/.fenix/__init__.py'」；本回合复核该软链现物仍悬空（目标 _surgeon/baseline/…20261214T150123Z 不存在）；harness 日志按 spec 计数各 7 轮失败（add-metrics-v3-outcome-product-layers、add-eval-observability-report、author-l2-greenfield-requirement-cards、add-fault-injection-gym、add-l2-featurebench-derivation）；修复提交 be18c6b（12-31 16:52 CST「admin: 修正验证契约 prepare 扫描范围——排除患者沙箱与符号链接」，verify.yaml +11/-4），现行 verify.yaml 已含 skip sandboxes 与 is_symlink 守卫；Administrator 处置记录（admin_alerts.json 1490 行附近）留有悬空链 120 条（.py 60 条）的 find -xtype l 计数。
  - 调查评估：在处置 add-metrics-v3-outcome-product-layers 验证 blocked（tester_run 未发生）时暴露。已核实单一根因：prepare 门起草于 2026-12-04（当时 evaluation/ 下只有交付脚本），2026-12-14 起沙箱布局进入 evaluation/sandboxes/（.gitignore 明示运行时产物不入库），悬空软链成为「只要残渣存在就必失败」的永久源——属契约扫描范围与运行时产物布局的结构性漂移，非一次性手误；排除 sandboxes 后 27 个交付 .py 全部语法健康（处置记录实证）。与存量关系：当次已由 be18c6b 根治（排除 sandboxes/ + is_symlink 免疫），患者只读纪律下悬空链不清理属预期，与知识域 patient-sandbox.md「运行时生成不入库」口径一致；另两笔同根因 Administrator 召唤按「有效契约不碰」纪律只修一次、其余转验证确认，处置面无重复劳动。结论：失误当日已闭环，残余价值是把教训固化成契约编写规范。
  - 建议：契约无需再修；把「交付物门禁必须声明扫描范围并免疫符号链接/gitignore 产物」沉淀为验证契约编写规范（经 /fenix-docs 或知识域补页），并在今后新增 prepare 类契约时默认套用该模板。

- **admin 处置用非法 choice_id 收尾，执行未生效且记录相悖**
  - 自进化：问题成立 / 建议合理 / ✓ 值得立项 · 处理：待处理 · 删除：否
  - 影响：Administrator run（管理员处置 agent）对 add-evaluation-integration-runner 交付物争议的裁决整体正确，但最后一步交框架执行的处置选项 choice_id='manual_fixed_reverify' 不在该信号（manual-intervention，人工介入类信号）的合法选项集内，执行被拒并留 ERROR——而处置记录的「最终结果」段却声明已走 reset_verification（BLOCKED→TESTING 重验直通道）完成，记录与执行事实相悖，需人工对照日志才能发现；spec 实际当日闭环（22:23 笔误修正、22:24 合并、22:42 verification-report 入库），直接损失为 1 次处置循环失效加一条误导性留痕。
  - 证据：admin_alerts.json 2443–2472 行记 action_taken=manual_fixed_reverify 与 error「非法 choice_id 'manual_fixed_reverify'（不在信号 'manual-intervention' 的选项集内）」及「choice 执行未生效」；相悖证据为同记录 summary 自述「choice 交框架后经 reset_verification 走 BLOCKED→TESTING 重验直通道」；git 侧 9acaf4b（22:23 admin 声明笔误修正）、55772a6（22:24 合并）、938f664（22:42 verification-report 入库）证明 spec 当日闭环。
  - 调查评估：在处置 add-evaluation-integration-runner 的 deliverable-dispute（实现 run 对交付物守卫缺件提出的异议）时暴露。已核实：choice 执行失败为框架执行器留痕实证；spec 最终解锁经由哪条路径（框架按预检自动复位，还是重试了合法 choice）在可达证据中未核实，故不写单一归因。执行层失误可确定的部分是 Administrator 在未对齐合法选项集的情况下自拟了语义化 choice_id；选项集究竟是未随派单上下文透出还是透出未被消费，二者未核实，建议需同时覆盖两侧。与存量关系：框架侧已有执行期校验（拒绝非法 choice 并留痕），缺口在写入期无预校验，且处置记录「最终结果」段不做与执行回执的一致性核对。结论：低成本但值得防复发的人机接口缺陷。
  - 建议：Administrator 派单上下文内嵌该信号的合法 choices 列表（id + label + desc），写入侧对 choice_id 做选项集预校验；处置记录落盘前用执行回执回填「最终结果」，回执失败时如实改写为「未生效 + 待重试」而非宣称完成。

- **harness 项目 14 角色模型链备用候选未注册空挂**
  - 自进化：问题成立 / 建议部分合理 / — 不需要
  - 影响：fenix-harness 项目（daemon 托管的 harness 自研项目，区别于本项目 fenix-sdlc-evolution）全部 14 个角色的模型链第二候选写成 strata-qwen4，而该名不在已注册 provider（bigmodel.cn、deepseek）之列——在 429 限流高发日，这条备用降级车道实为死条目，主候选冷却时角色链无有效退路；框架已按指纹逐角色发升级告警并给出修复指引，但窗口内 14 条告警全部仍是 handled=false（未处理），修复未确认落地。
  - 证据：/root/fenixd/.fenix/admin_alerts.json 2636–2685 行记 14 条「模型链配置错误」告警（administrator/arbiter/code-fix 等 14 角色，原始链条目 ['bigmodel.cn', 'strata-qwen4']，created 2026-12-31T14:35Z，handled=false）；本项目 .fenix/config.yaml 与 /root/fenixd/.fenix/config.yaml 均无 strata 引用；同窗本项目 spec-review 车道报「链上全部 1 个候选处于冷却/不可用（未启动进程）」（07:47Z 合并召唤信号 evidence）。
  - 调查评估：在排查当日日志 ERROR 聚合（数据摘要第 4 节 14 条 provider 未注册样本）时暴露。已核实：告警为框架配置体检自动产出，指纹、原始链条目与修复指引（编辑该项目 .fenix/config.yaml 的 agents.models.<角色>.provider 或经 Dashboard 修正）俱全；/root/fenix-harness/.fenix/config.yaml 现检索 strata 0 命中，与告警仍 open 相矛盾——配置可能在其他加载层或告警未复位，未核实，结论只写到「告警在案、修复未确认落地」的形态层。与存量工作关系：框架的未注册 provider 检测、指纹去重与热加载复位提示已覆盖发现面，缺口是修复闭环——告警发出后没有跟踪到落地的机制。结论：配置失误叠加闭环缺口，修复本身是分钟级动作。
  - 建议：落地修复并闭环：为 strata-qwen4 补 provider 注册或从链条目移除，确认热加载后同指纹告警自动复位；并给「模型链不可用」类告警加修复到期跟踪（如 24h 未处理自动升级提醒人工）。

### 可改进
- **[arbiter:run-meta] 解冻通道与 impl 预算闸门无联动（预算耗尽冻结的解冻秒级复发，处置动作空转）**
  - 自进化：问题成立 / 建议合理 / ✓ 值得立项 · 处理：待处理 · 删除：否
  - 影响：Arbiter 与人工对 impl_budget_exhausted 冻结的解冻处置在 used>=budget 时必然空转：每次解冻触发一次派发预检、秒级再冻结、再入处置链，烧处置链与 Arbiter run 预算且不推进 spec；下游依赖 spec 连带阻塞周期被拉长。上轮 Arbiter 因台账误读 used=0 解冻漏配预算面，若解冻结果有预算面校验提示即可避免。
  - 证据：core/state_machine.py:3478 unfreeze_spec 只清重启重验计数/error/frozen_until，不校验 _impl_run_budget_used 与有效预算的关系；core/pm_engine/budget.py:1225 派发前闸门 used>=budget 即冻结。实证：00:57:33.853 上一轮 Arbiter 解冻（unfrozen=True, unfreeze_status=ready）→ 00:57:35.149 spec_ready → 00:57:35.287 状态机写回 blocked/frozen（日志 43942/43948/43950），解冻到再冻结 138ms，零派发；.fenix/arbiter_ledger.jsonl id=arb-ledger-1798765053853-5f6b 的解冻处置因此完全无效。；触发 run_id=arbiter-run-meta-eval-sensitivity-batch-1798765055（签名 run-meta-eval-sensitivity-batch::impl_budget_exhausted，来源 chain-handoff:escalation-alert）
  - 调查评估：触发信号 impl_budget_exhausted（spec=run-meta-eval-sensitivity-batch）：'run-meta-eval-sensitivity-batch' 实现尝试预算耗尽（4/4），已冻结等待人工裁决。Arbiter 调查判定为框架缺口——修复涉及框架代码或产品面变更，超出处置白名单，记 todo 由自进化统一立项。
  - 建议：unfreeze_spec 在 _frozen_signal_type=impl_budget_exhausted 且 used>=有效预算时：解冻结果返回预算面提示（WARNING 留痕，提示需配套 budget_override/人工重置），或在解冻动作面上提供一次性派发豁免；同时解冻回执（side 返回值）携带 used/budget 快照，供 Arbiter/人工核对面板显示，防再次误读。
- **[arbiter:run-meta] 实现者归因读取陈旧 worktree 结果文件污染（stale result-file poisoning）**
  - 自进化：问题成立 / 建议合理 / ✓ 值得立项 · 处理：待处理 · 删除：否
  - 影响：实现/修复车道全部多轮 SPEC：任一轮 partial 申报后其 worktree 若未清理，其内结果文件即成毒源；后续每轮 success 收尾在本轮 worktree 清理后被归因器 glob 误采信 stale partial，被误判为同因失败连续重派，3 轮后误触熔断冻结转人工（本 case 实际发生，约 31 分钟 LLM 预算空转且 SPEC 停摆）。runner 层（本轮 worktree fresh 读取）与 engine 归因层（glob 读取）口径分裂使误判在常规观测面不可见。
  - 证据：两源互证：① 机制代码 core/pm_engine/engine.py `_read_implementer_result`（:2992，worktree 优先、仅 spec stamp 校验、无 mtime/轮次新鲜度校验）+ core/worktree_manager/queries.py `find_implementer_worktree`（:1284，impl-<spec>-* glob 取目录 mtime 最新）；② 实证 .fenix/logs/fenix-harness.log 行 43705/43767/43873：三轮（2027-01-01T00:32/00:38/00:50）归因 diagnosis 与残留文件 .claude/worktrees/impl-run-meta-eval-sensitivity-batch-1798739245/.fenix-run-result.json 的 summary 逐字符一致（含陈旧「269 passed」字样），而三轮 agent 层 terminal=success（同日志 43701/43763 及轮 3 转录）、主树共享结果文件 .fenix/.fenix-run-result.json 为 status=success。；触发 run_id=arbiter-run-meta-eval-sensitivity-batch-1798764631（签名 run-meta-eval-sensitivity-batch::redispatch_loop_detected，来源 chain-handoff:escalation-alert）
  - 调查评估：触发信号 redispatch_loop_detected（spec=run-meta-eval-sensitivity-batch）：'run-meta-eval-sensitivity-batch' 连续 3 轮以同一归因（指纹 7b618cbb110a）判失败重派，达熔断阈值——已冻结转人工处置，不再自动重派。Arbiter 调查判定为框架缺口——修复涉及框架代码或产品面变更，超出处置白名单，记 todo 由自进化统一立项。
  - 建议：① 归因读取对结果文件增加 run_started_at mtime 新鲜度校验（对齐 core/agent_runner/result_gate.py `_check_artifact_json_file` 既有 D2 机制与复用 worktree 豁免口径）；② 结果文件 schema 增加 run_id 字段，engine 归因层 fail-closed 校验仅采信本轮 run_id 的申报；③ partial 非收敛保留 worktree 时同步使其结果文件失效（改名迁移至 run 归档或空置）；④ runner 层终态与 engine 归因层判定分裂时做交叉校验，分裂即告警并以 runner 层 gate 结果仲裁。
- **[arbiter:run-meta] 长批次跨 run 接力无框架托管**
  - 自进化：问题成立 / 建议合理 / ✓ 值得立项 · 处理：待处理 · 删除：否
  - 影响：所有含长批次执行面的 SPEC（meta-eval 敏感度批量、月度回放、集成运行器等）在「单轮 turn cap + daemon 排水 + impl 预算」三重约束下只能靠实现者自装信号 handler 与孤儿进程侥幸接力，批次早夭→重派→再早夭循环烧预算至冻结；排水对中间层的误杀属框架编排缺陷，修复散落在各 spec 分支无法沉淀。
  - 证据：①分支提交 89ca02e：daemon 编排排水向进程树广播 SIGTERM 时 run_batch/run_replay 均有受控收口、唯独 run_meta_eval 中间层被误杀（exit 143），修复由实现者在 spec 分支自行完成而非框架代码；②a3 转录（archive/...-1798757192-a3.jsonl 尾部）申报「孤儿批次进程仍存活（3 个进程），下轮接力」，本调查时点 ps 已无该进程——孤儿进程接力不可依赖；③STATE 计数：_impl_run_budget_used=4/4、_redispatch_same_cause_streak=1，四次尝试全部耗在批次接力形态上；④评估域 knowledge 页自述长批次形态普遍（meta-eval 批量、月度回放、集成运行器）。；触发 run_id=arbiter-run-meta-eval-sensitivity-batch-1798760352（签名 run-meta-eval-sensitivity-batch::impl_budget_exhausted，来源 chain-handoff:escalation-alert）
  - 调查评估：触发信号 impl_budget_exhausted（spec=run-meta-eval-sensitivity-batch）：'run-meta-eval-sensitivity-batch' 实现尝试预算耗尽（4/4），已冻结等待人工裁决。Arbiter 调查判定为框架缺口——修复涉及框架代码或产品面变更，超出处置白名单，记 todo 由自进化统一立项。
  - 建议：框架级批次托管机制：impl run 派生长批次时向框架登记（进程表 + 排水白名单 + 受控收口契约统一覆盖 run_batch/run_replay/run_meta_eval 全部中间层），框架在排水时按登记保活或受控暂停、run 结束后由下一轮经幂等 seed_ledger 协议自动接力；或提供框架侧「批次委托」编排通道，把长批次从 agent 生命周期解耦为框架管理的作业对象。该修复涉及框架代码（B5 域），需自进化立项。
- **[arbiter:run-meta] spec-fix 现状断言无核验门**
  - 自进化：问题成立 / 建议合理 / — 不需要
  - 影响：spec-fix 车道产出的任务书修订可携带与仓库现实不符的现状断言直达实现车道：误导实现者（本例被实现者实证驳回，未致伪完成，但消耗了实现预算中的辨伪轮次）、诱发 deliverable-dispute 争议面、削弱任务书作为完成口径权威源的可信度；若无诚实实现者拦截，将直接产出伪完成交付物。
  - 证据：主树提交 72d0b3b（spec-fix）向 run-meta-eval-sensitivity-batch tasks.md 4.1 注入「现有 evaluation/runs/*.json 已满足（wo_blocked_env_gate 16 / weak_oracle_planner 7 / wo_completion_gate 5）」注解；三处独立证据否定：①a3 归档转录 findings（.fenix/runs/archive/impl-run-...-1798757192-a3.jsonl 行 665）按 _record_executed 有效口径实测 5/2/3；②本调查探针主树 evaluation/ 全树 0 条 wo_* 记录；③分支账本快照 13 行主臂 5/10。同形态前例：0a2e41e 与 f291442 同日多次改口径，spec_amendment_inflight 告警记录在飞期间框架外修订风险。；触发 run_id=arbiter-run-meta-eval-sensitivity-batch-1798760352（签名 run-meta-eval-sensitivity-batch::impl_budget_exhausted，来源 chain-handoff:escalation-alert）
  - 调查评估：触发信号 impl_budget_exhausted（spec=run-meta-eval-sensitivity-batch）：'run-meta-eval-sensitivity-batch' 实现尝试预算耗尽（4/4），已冻结等待人工裁决。Arbiter 调查判定为框架缺口——修复涉及框架代码或产品面变更，超出处置白名单，记 todo 由自进化统一立项。
  - 建议：spec-fix 硬门增设「现状断言核验」：修订文本中出现对仓库现状的量化断言（如记录数/格数/文件数）时，强制附只读核验命令与其输出留痕（提交信息或修订附注），核验不通过拒绝落库；或由巡检车道在 spec-fix 落地前跑机械核验并双源互证。
- **provider 限流饥饿无系统性对策，全天仅一次候选切换**
  - 自进化：问题成立 / 建议部分合理 / — 不需要
  - 影响：主 provider bigmodel.cn 的 429 限流贯穿全天：62 个 run 合计约 4 小时 9 分（14967.2 秒）的 API 停滞等待，implementer、planner-judge、planner-plan 三车道日停滞总量超 30 分钟告警阈值（约 73/44/91 分钟），敏感度批次实现 run 自证「并发 ≥3 路触发 4xx 冷却 → daemon 重派循环夭折」致 134 格批次仅 5 格拿到真实数据；而编排层全天仅执行 1 次 provider switched（车道候选环切换），07:47Z 更出现「链上全部 1 个候选处于冷却、未启动进程」的派发死局——降级机制在最需要的时刻没有形成纵深。
  - 证据：数据摘要车道级日汇总（implementer 4387.3s/18 run、planner-judge 2651.3s/12 run、planner-plan 5467.2s/17 run，合计 62 run 14967.2s，均为车道分量口径）；编排救回痕迹「provider switched=1」（spec-review add-diagnostics-aggregation，07:43Z，原因=429）；07:54Z 合并召唤信号 evidence 含 model-chain-unavailable（模型链全候选不可用的派发归因）与「all 1 candidates in switch/4xx cooldown」；run-meta-eval-sensitivity-batch 的 _impl_diagnosis 原文「bigmodel API 限流饥饿（并发 ≥3 路触发 provider 4xx 冷却→daemon 重派循环夭折）」。
  - 调查评估：在复盘敏感度批次连败与车道停滞日汇总时暴露。已核实：停滞量化出自框架 run_metrics 聚合的车道分量（非整晚总量口径），429 触发的一次成功切换与多处链耗尽并存；fenix-harness 项目第二候选未注册（见失误第 3 条）使部分角色本就只有一条活候选。根因评估：候选切换触发面只认 4xx/429，长停滞（planner-plan 单次最长 539.4s）不触发轮换；impl 车道对 provider 配额无并发节流，批次型任务并发 ≥3 即饥饿。与存量关系：编排候选环与冷却机制已存在（当日 1 次切换即其工作痕迹），缺口在触发面与节流策略，非机制缺失。结论：小时级/日的量级，值得 SPEC 立项。
  - 建议：立项「限流感知派发」：为 impl/planner 车道加 provider 配额预算与并发节流（4xx 冷却期自动降并发至串行）；把候选切换触发面从 4xx 扩展到长停滞（单 run 累计停滞超阈值即轮换候选）；车道停滞日汇总超阈值时对次日批次类 SPEC 自动降并发派单。

- **确定性失败走满廉价重试预算，升级拖延 61 分钟**
  - 自进化：问题部分成立 / 建议不合理 / — 不需要
  - 影响：验证环境阻塞（应用不可达，验证环境无法进入导致场景执行数为 0 的失败分类）命中 infra-retry 廉价重试车道（不计 env 冻结轮、不呼叫 admin 的直接重派通道）后，对同一确定性根因（悬空软链，见失误第 1 条）连续廉价重派：5 个 spec 各 7 轮、合计 35 轮 fail-fast、场景执行数全为 0，从首现 07:48Z 拖到 08:49Z 才自动呼叫 Administrator，每轮都完整空跑验证前置链。
  - 证据：fenix-harness.log 按 spec 计数 7×5=35 条「应用不可达」ERROR（UTC 07 时 7 条、08 时 30 条）；每条后伴随 WARNING「命中 infra-retry 廉价重试车道：不计 env 冻结轮、不呼叫 admin，直接重派验证」；升级发生于 08:49:42Z（「验证环境阻塞（应用不可达）第 1 轮，自动呼叫 Administrator 处置」）。
  - 调查评估：在处置验证阻塞风暴时暴露。已核实：35 轮失败指纹完全一致（同一 FileNotFoundError 路径），即失败是确定性的、重试成功概率为零，而廉价车道的设计前提（环境瞬态故障）在本案不成立。根因评估：廉价重试车道缺「同指纹连续失败即升级」的短路条件，只能等轮次或时间预算耗尽。与存量关系：升级链本身工作正常（07:54Z 与 08:49Z 各触发一次合并召唤，升级条件为同指纹 ≥2 次且间隔 ≤5 分钟），缺口仅在重试车道不消费该指纹信号提前止损。结论：小改动，当日即有 35 轮空转的实证收益。
  - 建议：给 infra-retry 廉价车道加指纹短路：同一失败指纹连续 ≥3 次重派仍失败即跳过剩余重试预算、直接触发环境阻塞升级，预计可将同类阻塞的升级时延从小时级压到分钟级。

- **终态 run 过程性催办无老化出口，催办噪声累积**
  - 自进化：问题成立 / 建议部分合理 / — 不需要
  - 影响：告警台账对已终态 run 的过程性观察缺乏自动老化出口：3 条 run_stall_budget_warning（run 过程 API 停滞超预算的观察类告警）指向 2026-12-13~15 的历史 run，run 早已终态、无进行中浪费面，却持续产生超 24 小时的催办噪声，占据当日 Administrator 处置的核查面（该次处置附带核查 5 条超 24h 催办，其中 3 条即此类陈旧 stall 观察）。
  - 证据：Administrator 处置记录（admin_alerts.json 2466 行处置时间线第 8 步）：「3 条 run_stall_budget_warning（run code-review-1797008573/1797094816/1797181445）核实为 2026-12-13~15 历史 run 的过程性停滞观察，run 均已终态、无进行中浪费面」，并自建议「为终态 run 的 stall 观察记录加自动归档」；另 2 条催办为 stray 首现提示，已由 307fabf 等提交收口。
  - 调查评估：在处置 add-evaluation-integration-runner 争议的附带催办核查时暴露。已核实：该观察出自 Administrator 处置留痕（引用具体 run id 与核查结论），属既有证据转述而非新推断；告警台账已有指纹去重与 24h 滚动静默窗，但对「对象 run 已终态」这一老化条件不感知。根因评估：告警生命周期未挂接 run 生命周期，属可观测性卫生缺口。与存量关系：admin 噪声治理此前已有合并召唤与节流成果（07:54Z 信号合并即一例），本条是其自然延伸，未见重复立项。结论：低成本、高确定性的台账改进。
  - 建议：给观察类告警（run_stall_budget_warning 等）挂接 run 终态钩子：对象 run 终态落定后自动归档其过程性观察并停止催办计时，台账仅保留终态后仍有进行中浪费面的条目。
### 知识真相源
- audit 待人工发现：spec/knowledge/domains/ablation-evaluation/l2-derivation.md：锚点悬空: data/l2a/tasks/l2a-

## 2027-01-02

### 浪费
- **评测批次7格被截断误判fail折损约2.5小时当量补跑**
  - 自进化：问题成立 / 建议合理 / — 不需要
  - 影响：first_eval（第一次评估的 L1 批，即 20 格分层基线批）有 7 个格因非判定性中断被记为有效 fail 而进入人工补跑清单：1 格裸臂环境缺陷（IS_SANDBOX 未注入导致 claude CLI 拒绝 root 下 bypassPermissions）、3 格并行度切换误杀、3 格主机级重启截断伪影；按 P1 同格参照 wallclock（1834–7190 秒/格）折算约 2.5 小时以上串行当量的重跑消耗，实际以 4 路并行自 22:00 补跑至次日 00:10 重聚合收口。若无人识别伪影，3 格截断 fail 将直接污染评测 pass 率。
  - 证据：docs/research/2026-12-31-auto-research-loop-eval-set-design.md 第 768/770/771 行（提交 e8e3e1c、427b872、a72b57e 逐一入库）：第 770 行记「切换 kill 了 2 个在飞 bare 格（9 min 进度，rc=-15，非 infra）→ L1 批后补跑清单累计 4 格」，第 771 行记 05:40:43Z（13:40 本地）主机级 fenixd 全量重启截断 3 个 R 组 baseline 格（fix-mobile-breakpoint-hook-tables、add-verify-contract-autodraft、fix-provider-transient-backoff，P1 同格均 pass）→ 补跑清单累计 7 格；22:00 补跑批 first_eval_rerun 共 8 格（另含 dsh-primary.baseline）由提交 10ba366 启动、e89a9f1 重聚合（70 条记录）收口。
  - 调查评估：在处置 first_eval L1 批运行时暴露。已核实事实：三个文档行的补跑清单累计口径经 git show 核对一致（1→2 路切换杀 1 格、2→4 路切换杀 2 格、主机重启截断 3 格、IS_SANDBOX 缺陷 1 格）；截断 3 格被记 verdict=fail（有效失败）而非 infra（基础设施类失败，可自动重跑），属判定面缺口（见 improvements 对应条目）。根因分层：IS_SANDBOX 为实现缺陷，已由 SPEC fix-run-bare-sandbox-env 根治并蒸馏成知识页 bare-arm-sandbox-env，不再立项；切换误杀与主机重启截断属「批量评测格对非判定性中断无豁免」的系统性缺口，靠人工巡检才识别为伪影。与存量工作关系：impl 车道的排水误杀已有既有条目「[arbiter:run-meta] 长批次跨 run 接力无框架托管」在案（daemon 排水面），本条是评测车道的损失记录，不重复。结论：损失已由补跑消化、最终数据面干净（n=20/12 配对），残余价值在判定面与编排面修复，分别由 improvements 与 mistakes 条目承接。
  - 建议：落地 run_replay 把 shutdown-interrupted 识别为 infra 的判定修复与 run_batch drain 信号（见 improvements 与 mistakes 对应条目）；IS_SANDBOX 修复已收口无需再动。

### 失误
- **评测并行度切换直接终止在飞格3格进度归零**
  - 自进化：问题成立 / 建议部分合理 / — 不需要
  - 影响：评测并行度两轮提升（1→2 路、2→4 路）各直接终止了在飞格进程：13:10 切 2 路时杀掉 add-spec-archive.baseline（仅 2 分钟进度）、13:19 升 4 路时杀掉 2 个在飞 bare 格（各 9 分钟进度，rc=-15 即 SIGTERM 强杀退出码），3 格进度归零全部进补跑清单，每格重跑按 P1 参照为 30 分钟级 wallclock 与相应 token——而等待自然收口最多只需约 9 分钟。
  - 证据：docs/research/2026-12-31-auto-research-loop-eval-set-design.md 第 768 行（提交 e8e3e1c）原文「副作用：切换时 kill 了在飞的 add-spec-archive.baseline（仅 2 min），账本记 framework-error（非 infra 不自动重跑）」；第 770 行（提交 427b872）原文「切换 kill 了 2 个在飞 bare 格（9 min 进度，rc=-15，非 infra）」与教训原文「切换并行度应等在飞格自然收口，或给 run_batch 加 drain 信号」。
  - 调查评估：在处置 first_eval Phase 2 并行度提升（用户指令授权升路）时暴露。已核实事实：两轮切换的误杀记录与补跑清单口径均在文档与提交中可回溯；被杀格账本记 framework-error（非 infra），不进自动重跑。根因：操作面按「立即生效」终止在飞进程，而编排面 run_batch（L1 批并发调度器）没有 drain（排水，即等在飞作业自然收口再切换的信号机制）原语可用——执行选择了最快路径、系统没提供优雅路径，属执行失误与编排缺口复合，主责记执行侧（等待成本远低于重跑）。与存量工作关系：判定面缺口由 improvements 的 run_replay 条目覆盖；impl 车道同类排水问题已有既有 arbiter 条目，本条是评测车道 run_batch 面，不重复。结论：教训已记录在案，执行规程可立即改，编排修复随 improvements 立项。
  - 建议：评测操作规程固化「并行度切换等在飞格自然收口后再生效」；run_batch 增加 drain 信号，与 run_replay infra 判定修复同批立项（设计可共享）。

### 可改进
- **token预算告警滞后一档超支66%且升级无人核销**
  - 自进化：问题成立 / 建议部分合理 / — 不需要
  - 影响：SPEC run-meta-eval-sensitivity-batch（评测集灵敏度与特异性检验批次）的 spec 级 input token 预算 50M（.fenix/config.yaml 第 21 行 token_budget_millions 全局默认）最终累计用到 83.18M（166%，超支 66%）、成本 $54.13；预算告警直到用量已达 124.7% 才同秒齐发 95% 与 100% 两档，此后批次又多烧约 20.8M input token，两条升级至今无人处置，将随超 24 小时机制空转催办。
  - 证据：admin_alerts.json 中告警 7339452245d1（token 预算 95% 档 major 升级）与 5f83850e840b（100% 档 warning 升级）created 同为 2026-12-31T23:39:11.9xZ、evidence 均 ratio=124.7%（62.34M/50M），均 handled=false；STATE.md 该 spec 现值 _tokens_in=83177214、_cost_usd=54.13、status: pushed；告警自述「本告警不自动冻结 spec」，choices 含 raise_budget/ignore/freeze_stop_loss 三个选项但从未被消费；台账中无 80% warn 档对应条目。
  - 调查评估：在处置该批次 SPEC 任务 4.1（全臂批量运行）时暴露。已核实事实：台账仅两档告警且同秒齐发、数据同为 124.7%，说明预算检查按 run 收尾节拍运行，单个长 run（本窗口 Max-turn 失败件达 600 轮级）一次即可跨过整档阈值；告警纯建议性（不自动冻结），批次在超预算状态下继续消费至 166% 后自然收口，全程无人拉过任何选项。根因：检查节拍与长批次消耗速率不匹配（滞后不可避免但可注记）+ 预算面纯告警无默认动作（超支既无止损也无知情确认）+ 升级在 spec 终态后无核销。与存量工作关系：核销缺口与既有条目「终态 run 过程性催办无老化出口」同族（该条管 run 级观察老化）但对象不同，建议合并立项；批次 token 预算未按格数定标（知识页 meta-eval-batch 只定了 $300–400 金额面），可与既有「[arbiter:run-meta] 长批次跨 run 接力无框架托管」的派单预检建议联动。结论：本轮超支本身属批次合理消耗（最终交付完成），真实损失是观测与闭环双缺口，证据链完整可立项。
  - 建议：立项「spec 预算告警实时化」：预算检查挂 run 收尾钩子并对跨档情形只发最高档、注记「已跨 N 档 + 滞后时长」；批次型 spec 派单前按格数/臂数预估 token 预算写入 SPEC；升级核销机制与「终态 run 过程性催办无老化出口」条目同批落地。

- **同会话attempt指标归并失败run被标成功收尾**
  - 自进化：问题成立 / 建议合理 / ✓ 值得立项 · 处理：待处理 · 删除：否
  - 影响：本窗口初筛离群行 8 条中 3 条（同一 run 家族）全部失真：a1/a2 两条 Max-turn（600 轮上限耗尽、剩 11 任务）失败 run 在摘要第 6 节被标「成功收尾」，三条 cost_usd 完全相同（31.13436400000001，为 implementer 组中位 7.04 的 4.4 倍）——真实形态是三次尝试共用一个 CLI 会话接力续跑，该金额是会话累计成本被按 attempt 三重计数，失败 attempt 的真实轮数（601/600）被 a3 的 349 轮覆盖、在任何取指标索引的观测面不可见。
  - 证据：三份 run 档案 .fenix/runs/archive/impl-run-meta-eval-sensitivity-batch-1798757192-a1/-a2/-a3.jsonl 的 session_id（CLI 会话标识）同为 b0c23375-68a2-435e-a3b3-25e5c00c25df（同会话续跑）；a3 的 result 事件 total_cost_usd=31.13436400000001（会话累计值），a1/a2 档案 run_metrics 行无 cost 字段（input_tokens=0，usage_missing 即用量缺失注记）；core/dashboard/data/runs.py 的 load_run_metric 用 _strip_run_attempt_suffix 把 -a1/-a2/-a3 归一到基础 run_id、指标索引同名字段后行胜出；数据摘要第 2 节把 a1/a2 列为失败样本、第 6 节却标成功收尾，同页自相矛盾。
  - 调查评估：在复盘该批次 SPEC 失败链（其机制缺口已有既有 arbiter 条目在案，本条不涉）时暴露的独立观测面缺陷。已核实事实：归并设计在源码注记中是「一次 run = 逻辑整体，含多 attempt」的有意行为，但初筛离群按 attempt 文件逐条输出时复制了同一份归并值，失败 attempt 的过程指标与终态被最后成功 attempt 静默覆盖。根因：指标索引按基础 run_id 归并 + 摘要按 attempt 文件展开，两层口径未对齐。与存量工作关系：无既有条目覆盖，本窗口 8 条离群行中 3 条皆此形态，是离群初筛最主要的失真源；第 2 节与第 6 节的矛盾即两视图未对齐的直接证据。结论：观测面缺陷、证据链完整，值得立项修复。
  - 建议：指标索引按完整 attempt id 分键，或初筛离群对同基多 attempt 输出单行合并注记（成本标「会话累计」、终态逐 attempt 列出失败/成功）；摘要第 2 节与第 6 节对同族 run 的终态标签做一致性对账后再落笔。

- **run_replay漏判关停截断伪影为有效fail**
  - 自进化：问题成立 / 建议合理 / — 不需要
  - 影响：复发敞口：任何主机级重启或 daemon 关停都会把在飞评测格记成 verdict=fail（有效失败、非 infra、不进自动重跑），若无人核查伪影即直接污染评测 pass 率；本次 3 个 R 组 baseline 格在 25 分钟处被截断（P1 同格参照均 pass，2735/1834/4657 秒），靠人工识别后手工补跑才保住数据面。
  - 证据：evaluation/run_replay.py 第 1287 行附近仅把「daemon 非零退出且未达终态」判 infra_daemon_exit（infra 收口、rc=2 可重跑），优雅关停（rc=0 且 final_status=testing）落到 judge() 被判有效 fail；框架侧 [shutdown-interrupted] 截断标记已存在（core/agent_runner/runner.py 第 742 行守卫、maintenance_runs.py 第 506 行前缀）但 run_replay 判定面不消费；docs 巡检第 771 行（提交 a72b57e）已显式列为「评测器改进项（下轮立 SPEC）：run_replay 应把 daemon 日志含 terminated by daemon shutdown/shutdown-interrupted 识别为 infra 截断（rc=2 可替换重跑），而非判 fail」。
  - 调查评估：在处置 first_eval L1 批的主机级 fenixd 全量重启事件（05:40:43Z，全部 13 个 fenixd 同毫秒 Shutting down；重启根因未定、多假说并存——外部 pkill/另一会话/框架级重启，文档已排除 supervisor 重启请求、OOM 与操作者本人工具调用，本条不对重启本身下单一归因）时暴露。已核实事实：运行面标记与判定面脱节，截断格走 judge() 记有效 fail，伪影只能靠人工比对 P1 同格识别。根因：run_replay 的 infra 判据只有「daemon 非零退出」一种形态，未覆盖优雅关停形态，属判定面单点缺口。与存量工作关系：评审员已在 docs 显式登记该改进项，本条是把它转成可立项台账而非重复发现；与 waste 条目（损失记录）、mistakes 条目（切换误杀）互补，三面合成批量评测对中断的完整处置链。结论：证据充分、修复面明确（单点判据加用例），可直接起草 SPEC。
  - 建议：run_replay 判定前读 daemon 日志与 run 记录的 shutdown-interrupted / terminated by daemon shutdown 标记，命中即按 infra 收口（rc=2）进既有自动重跑协议；补用例锁定「优雅关停截断必须判 infra 而非 fail」。

- **自愈类升级无事实核销已挂28.6小时空转催办**
  - 自进化：问题成立 / 建议合理 / ✓ 值得立项 · 处理：待处理 · 删除：否
  - 影响：stale_code_dangling_timeout（daemon 持旧代码悬空超时后自动触发规划性重启的升级信号，升级即台账中需人工确认的高优告警）两例至今 handled=false，第一例已挂 28.6 小时并触发「超 24h 未处理」催办——而其描述的动作（规划性重启）框架早已自动执行完毕（排水窗 300 秒、supervisor 拉起新进程、零人工介入），催办没有任何可做之事，纯占 Administrator 核查面。
  - 证据：admin_alerts.json 两例 created 2026-12-31T13:25:04.891Z（21:25 本地）与 2026-12-31T21:29:48.546Z（05:29 本地）均 handled=false；.fenix/restart_history.jsonl 记 2026-12-31T21:29:48.560Z 重启（与第二例同秒）；docs 巡检（提交 3b1f19e）原文「排水窗 300s 后 supervisor 于 21:34:56Z 拉起新进程……零人工介入」；数据摘要第 3 节「[超24h] 已登记 28.6 小时未处理」即第一例。
  - 调查评估：在 daemon 自愈重启事件后暴露（非 SPEC 工作流）。已核实事实：升级描述的重启动作已有执行留痕（restart_history 与巡检记录互证），处置动作实质已完成但台账无「事实已闭环」核销通道，只能等人工点掉；第一例（13:25:04Z）是否有对应重启执行未在 restart_history（现存仅 2 条，疑有轮转）核实，标注未核实、不影响缺口判定。根因：升级台账的生命周期不感知对象事实（重启已执行、spec 已终态等），核销完全依赖人工。与存量工作关系：与既有条目「终态 run 过程性催办无老化出口」同族——该条管 run 级过程观察的老化归档，本条把同一思路扩到升级级（对象是已自愈的运维升级），建议两条合并立项、一个批次落地；本窗口 token 预算两例未核销升级（见同级条目）是同一缺口的第二形态。结论：低成本台账改进，催办噪声每次占用处置核查面，值得落地。
  - 建议：给升级台账加事实核销钩子：升级描述的动作已有执行留痕（restart_history、spec 终态、处置回执）时自动标注「已自愈-待人工确认」并停止 24h 催办计时，人工只需复核异常案例；与「终态 run 过程性催办无老化出口」条目合并立项。
### 知识真相源
- audit 语义项转写失败：contradiction（spec/knowledge/domains/ablation-evaluation/benchmark-audit.md × spec/knowledge/domains/ablation-evaluation/canary-release-gate.md），请人工核查
