## 2026-12-04

- 自上次自省以来无 SPEC 活动，跳过自省。
### 知识真相源
- audit 待人工发现：spec/knowledge/domains/ablation-evaluation/swebench-executor.md：锚点悬空: F2P/P2P
- audit 待人工发现：spec/knowledge/domains/ablation-evaluation/replay-scheduling.md：锚点悬空: 3/4
- audit 待人工发现：spec/knowledge/domains/ablation-evaluation/patient-sandbox.md：锚点悬空: 1/2
- audit 待人工发现：spec/knowledge/domains/ablation-evaluation/metrics-aggregation.md：锚点悬空: evaluation/runs/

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
  - 自进化：问题成立 / 建议合理 / ✓ 值得立项 · 处理：待处理 · 删除：否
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
