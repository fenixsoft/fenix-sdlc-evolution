# Fenix SDLC 实践论文：选题参考与写作提纲

> 日期：2026-12-31 ｜ 作者：lead（DSH）
> 输入：① arXiv 9 篇同体裁论文全文结构抽取（§1）；② `https://dev.icyfenix.cn/why.html` 的问题叙事（§2）；③ 前一份报告《arXiv AI-Native SDLC 文献综述 × fenix-harness 对标分析》的文献池（121 篇）
> 产出：体裁与叙事分析 → 8 个候选选题（含推荐）→ 旗舰选题的逐节提纲 → 两个备选的紧凑提纲 → 语言风格手册 → 数据准备清单

---

## 1. arXiv 同体裁论文分析：格式、叙事逻辑、语言风格

### 1.1 样本与体裁分类

抽取了 9 篇与「fenix 实践论文」最接近的论文全文（arXiv HTML），按体裁分五类：

| 体裁 | 论文 | 篇幅 | 结构 | fig/tab |
|---|---|---|---|---|
| **A. 系统论文 + benchmark** | HoH [2609.01481](https://arxiv.org/abs/2609.01481) | ~9.6K 词 | Intro → Related → Method → Experiments(benchmark: setup/results/ablation) → Experiments(multi-day case) → Conclusion → 附录(方法/协议/全结果/定性) | 18 / 25 |
| **B. 早期部署报告** | Meta-Engineering Harness [2605.25665](https://arxiv.org/abs/2605.25665) | ~3.6K 词 | Intro → Problem Setting → Architecture → Contracts/Agents → Verification → Pipeline → **Case Study** → Metrics & Early Evidence(**with caveats**) → **Limitations（8 小节）** → Related → Artifact → Discussion | 2 / 5 |
| **B'. 设计与经验研究** | Loop Engineering [2611.18571](https://arxiv.org/abs/2611.18571) | ~4.9K 词 | Intro → Background(**failure model**) → Model(six-part contract / version-bound auth / evidence-gated completion / safety properties) → Production Realization → Early Evaluation(audit / three paths / **drift episode 详案**) → Related → Discussion → Limitations → Artifact/Ethics/GAI 披露 | 3 / 7 |
| **B''. 生产验证系统** | Kitchen Loop [2603.25697](https://arxiv.org/abs/2603.25697) | ~11.5K 词 | Core Contributions → TL;DR → Thesis → Related(+Our Differentiation) → Method → QA → Drift Control → Architecture → Case A → Case B → Cost → **Safety Record(incidents / why zero / honest limitations / when NOT to use)** → Generalization → Conclusion(**testable hypotheses**) | 8 / 39 |
| **C. 工业经验报告** | London Insurance [2612.15607](https://arxiv.org/abs/2612.15607) | ~3.9K 词 | Intro → Background → Context → Practices(6 小节) → Results → Threats → **Lessons Learned** → Conclusion → Competing Interests | 0 / 1 |
| **D. 第一人称案例 / 中程理论** | Cheap Code, Costly Judgment [2607.01087](https://arxiv.org/abs/2607.01087) | ~7K 词 | IEEE 编号；Intro → Background(knowledge gap) → **Methodology(RQ / design / data / researcher role)** → Case → Results(incident coding) → **Middle-range theory + testable propositions** → Discussion → Threats(construct/internal/external) → Ethics → Open Science | 21 / 2 |
| **E. 过程形式化 / 范式** | SDAD [2608.20341](https://arxiv.org/abs/2608.20341) · SE 3.0 [2612.25996](https://arxiv.org/abs/2612.25996) · SDD for Agentic SE [2609.00252](https://arxiv.org/abs/2609.00252) | 5–14K 词 | History/paradigm → Framework → **Metrics** → Comparative table → Research agenda → Discussion(**claims / does not claim**) → Conclusion | 2–10 / 3–7 |

### 1.2 五种叙事逻辑（可复用的「故事弧」）

| 弧 | 推进顺序 | 代表 | 适用 fenix 的部分 |
|---|---|---|---|
| **弧 1：前提反转 → 后果 → 机制 → 证据** | 经济学前提（代码贵）→ 前提坍缩 → 瓶颈迁移到验证/判断 → 机制是对后果的回答 → 结果 + 明示边界 | London Insurance、Cheap Code、SDAD | **与 why.html 的叙事完全同构**：「传统 SDLC 按『写代码最贵』设计 → AI 压缩构建 → 瓶颈移到人速环节 → Fenix 的循环」 |
| **弧 2：失效模型 → 设计需求 → 实现 → 早期证据 → 诚实边界** | 先列生产中什么会坏（failure model），逐条导出设计需求，再展示实现与工件审计，用一个「漂移事件」做详案，最后明说「不声称什么」 | Loop Engineering、Meta-Engineering Harness | fenix 的 15 场景就是现成的失效模型；「伪失败防线」「验证停止不对称」「运动员也当裁判」可直接映射 |
| **弧 3：问题 → 系统 → benchmark → 消融 → 长程案例** | 摘要先给数字；消融归因到组件；长程案例补外部效度 | HoH | fenix-sdlc-evolution 的消融协议（P1 基线 0.85 / 0.907 / 噪声底线 5/6）与 629 个自举 SPEC |
| **弧 4：历史 → 范式 → 框架 → 度量 → 经济学** | 把工作放进范式谱系，定义框架与度量，提出研究议程 | SDAD、SE 3.0、SDD for Agentic SE | fenix 的「氛围编程 vs 软件工厂」两层模型与 15 问题覆盖矩阵可升格为分析框架 |
| **弧 5：研究问题 → 案例 → 扎根理论 → 可检验命题 → 效度威胁** | 定性 SE 标准弧 | Cheap Code | fenix 的 self-review → evolution 记录可**检验** Cheap Code 的 governance conversion 命题 |

### 1.3 结构惯例（跨 9 篇的共性）

- **引言 4–6 段**：①前提/转变一句定调；②gap（「Yet…」「This framing is insufficient…」）；③「We present X」+ 机制一长句并列动词；④证据带数字；⑤贡献列表 3–5 条（bullet）；可选⑥章节导航。
- **Related Work 放法两派**：系统论文（HoH）放第 2 节；经验报告（London、Meta-Engineering）放倒数第 2–3 节。末尾必有「Our Differentiation」或「Synthesis and research gap」小节。
- **Limitations 必须有名有姓**：按威胁命名小节（Contract Incompleteness / Shared Model Blind Spots / Human Bottlenecks…），而非一段带过。Kitchen Loop 甚至有「When the Kitchen Loop Should NOT Be Used」。
- **「不声称」段落**：Loop Engineering「The study is not a controlled benchmark and does not establish causal productivity or general safety」；SE 3.0「What SE 3.0 does not claim」；London「single-case, uncontrolled observations」。
- **表格三件套**：范式/流程对比表（SDLC 2020 vs 2026；Human Prompt Flow vs Fenix）、覆盖矩阵、度量定义表。
- **图四件套**：循环/状态机图、三权分立或分层架构图、迭代时间线、消融设计图。
- **可复现性声明**：HoH 附录 B.9 Reproducibility Artifacts；Meta-Engineering「Artifact Availability」；Loop「Artifact and Ethics Statement」+「Generative AI Use Disclosure」。
- **数字格式**：精确到小数（+52.25%）；必带 N= 与时间窗；阴性结果照报（HoH 消融 −7.85 / −6.28）。

### 1.4 语言风格

| 维度 | 观察到的惯例 | 例 |
|---|---|---|
| 摘要长度 | 150–250 词，5–7 句 | HoH 摘要：问题 / 提出 / 机制 / 三个 benchmark 数字 / 长程案例 |
| 第一句 | 陈述前提或问题，不寒暄 | 「AI-native software development is often evaluated at the level of individual models…This framing is insufficient…」 |
| 机制命名 | 系统有名 + 机制有专有名词（大写） | Unbeatable Tests、Drift Control、Version-Bound Authorization、Four-Way Failure Arbiter、Six-Part Loop Contract |
| 并列动词句 | 「We present X: a … that transforms…, routes…, performs…, and continuously improves…」 | Meta-Engineering Harness 摘要 |
| 对冲词 | early evidence、design-and-experience study、candidate middle-range theory、remains an empirical question、does not establish | 全部 9 篇 |
| 否定式边界 | 「The claim is not that… The claim is narrower: …」 | Loop Engineering |
| 段落节奏 | 短段落（3–6 句），每段首句是主题句；少用第一人称单数 | — |
| 数字位置 | 摘要与引言第 4 段必给核心数字；结果节按 RQ 分小节 | — |

---

## 2. why.html 的问题叙事（论文素材的「故事核」）

why.html 已经把论文最难的部分——**问题定义与完备性论证**——做出来了：

| 元素 | 内容 | 论文中的位置 |
|---|---|---|
| **核心命题** | 传统研发流程的每道控制都以「由最聪明的人来写代码最贵」为前提；AI 把编码成本压到近零，前提动摇，瓶颈移到仍以人类速度运转的理解与验证环节 | 摘要第 1 句、引言第 1 段、§2 开头 |
| **真实故事** | 巴西工程师 40 万行 / 150 功能 / 前两周势如破竹 → 每个新功能坏三个旧功能 → 公开承认失控 | 引言第 2 段（钩子） |
| **外部证据** | METR RCT（预期 +24% / 自认 +20% / 实际 −19%，arXiv 2507.09089）；DORA 2024（AI 采用率每 +25% → 交付稳定性 −7.2%，39,000+ 受访者）；LinearB 2026（30 天合并率 32.7% vs 84.5%，审查等待 4.6×，810 万 PR）；Faros（未审查合并 +76.3%） | §2 失效模型的总表 |
| **前提反转** | 构建坍缩为几小时，规划/审查/审批/部署原封不动；省下的时间变成等待与审查（归纳入 Anthropic AI-native SDLC playbook 2026-08） | 图 1「前提反转」 |
| **三条路径** | A 瓶颈迁移（时间）/ B 理解赤字（认知）/ C 制度滞后（组织）；完备性判据：任何「代码变便宜」引起的问题必落三者之一 | §2.1 分类轴 |
| **15 个场景** | 定义段 D1–D3（模糊意图直达代码 / 串行交接翻译损耗 / 知识策略滞后）；构建段 B1–B3（知识随会话归零 / 计划只在脑海 / 原型到生产鸿沟）；验证段 V1–V3（验证税 / 审查被绕过 / 运动员也当裁判）；交付 P1–P2、M1（治理门人速开合 / 缺审计链 / 反馈不闭环）；横切 X1–X3（角色未重定义 / 效率隐藏 / 工具蔓延与技能退化）；每张卡：场景 / 传统假设如何被打破 / 证据 / 自检信号 | §2.2 失效模型表（论文的核心贡献之一） |
| **两层答案** | 氛围编程（人发起、Agent 执行）能解 D/B 段，解不了 V 段——单会话里 Agent 自己查自己就是 V3；软件工厂（daemon 常驻、状态机派发）才能把验证从人身上移走 | §2.3 或 §3.1 的分析框架 |
| **覆盖矩阵** | 15 问题 × 两层 × {完整 / 部分 / 未覆盖} + 主机制 + 缺口说明；氛围编程 0 完整，软件工厂 8 完整 7 部分 | 表：coverage matrix（Kitchen Loop 的 Coverage Matrix 同款） |
| **六组机制** | 三权分立（写/验/裁 + 人审推送）；事实源；评审与计划；验证与裁决（零 LLM、伪失败防线、熔断数值、禁止弱化检查、fast-track 诚实边界）；治理与保障（11 态、唯一人工门、Provider 隔离、信号分流、冻结、行车记录仪）；知识；反馈与进化 | §3 系统设计的主干 |
| **对照表** | 人工 Prompt 开发流 vs Fenix 闭环（意图载体 / 计划 / 验证者 / 裁决 / 失败处理 / 约束方式 / 知识沉淀 / 可见性） | 表：comparison |
| **一句话定位** | 「软件工厂不是依靠强大的模型和精细的提示词技巧，是可被机器执行的流程与约束」「这是 Fenix 对抗软件熵增的方式」 | 摘要 / 结论的 thesis 句 |

**与文献的对接点**（让论文的「证据」列从行业报告升级为同行评审文献）：V1 验证税 ↔ Soei 的 57.8% 完成标记无证据；V3 运动员也当裁判 ↔ Verification-Stopping Asymmetry、EPIC 的 builder-reviewer collusion；B1 知识归零 ↔ Intent Debt、Stratum；P2 缺审计链 ↔ Justifiability；X2 效率隐藏 ↔ METR/DORA。前一份报告 §6 已逐条给出引用口径。

---

## 3. 选题参考：8 个候选 + 推荐

评估维度：**独特性**（别人没有的证据）× **可证性**（现有数据能否支撑主张）× **风险**（审稿人会攻击哪里）× **体裁/场刊**。

| # | 选题 | 一句话 thesis | 核心证据（已有 / 需补） | 体裁与场刊 | 风险 | 评价 |
|---|---|---|---|---|---|---|
| **T1** | **旗舰：确定性门禁的 AI-Native SDLC 循环** | 纪律不靠 prompt 自觉，靠可执行门禁：一个以 SPEC 为事实源、写验裁三权分立、零 LLM 验证、证据裁决、预算熔断、知识蒸馏与自进化的软件工厂，及其 600+ 自举 SPEC 的实践证据 | 已有：629 归档 SPEC、644 知识页、P1 基线、15 场景失效模型、覆盖矩阵。需补：门命中计数、按 SPEC 成本/轮次分布、evo 接受率、第二个项目（本仓库即是） | 弧 1+2+3 混合；ICSE-SEIP / FSE Industry / EMSE 期刊 | 单项目自举 → 外部效度；需明示 | **★★★★★ 推荐** |
| **T2** | **验证与裁决：冻结场景、独立验证器、证据裁决** | 针对验证停止不对称与 Oracle 弱化，把「判通过」从模型手里拿走：场景冻结 + 独立 verifier + 零 LLM 引擎 + 逐断言归因 + 证据级别 + 熔断 | 已有：消融臂 `wo_verify_engine` / `wo_attribution`、P1 基线、伪失败防线清单。需补：P2 臂结果、硬门拦截统计、归因分布 | 弧 3；ICSE / ASE 技术论文 + 实证研究 | n=30 的统计功效；需重复运行与连续指标 | **★★★★☆ 技术主线** |
| **T3** | **自举 harness：治理转换的 600 次实践** | fenix 用自己改进自己：每日自省 → 进化复核 → evo-* SPEC；这是 Cheap Code「governance conversion」中程理论的可检验实例 | 已有：todo.md 条目、evo-* 归档数、四门立项记录。需补：接受率、复发率、前后度量 | 弧 5；EMSE / IEEE Software / ICSE-SEIP | 自我报告偏差；需预注册命题 | ★★★★☆ 理论对话性强 |
| **T4** | **Harness 级度量学与可重复性基线** | 给 AI-Native SDLC harness 一把外部标尺：度量字典、尺子独立原则、冻结尺注入、预算对齐双口径、噪声底线 | 已有：度量字典 v2.1、消融协议 v2.1、P1 基线 45 条记录、可重复性子研究 | 弧 3；MSR / ICSME / EMSE measurement | 样本小；但方法论本身是贡献 | ★★★★☆ 可独立成文 |
| **T5** | **规则而非历史：从归档 SPEC 蒸馏知识真相源** | 对抗「知识随会话归零」：归档即蒸馏、只留现行规则、每日体检、index-first 消费 | 已有：644 页 / 31 域 / 体检六类病灶。需补：`knowledge_page_hit`、蒸馏产率、消融 `wo_distill` 结果 | 弧 2+3；ICSE / FSE 工具或实证 | 消费有效性未测 | ★★★☆☆ |
| **T6** | **工具演示：Fenix Harness** | 一个 harness 中立、文件即状态的自治交付框架（Dashboard、双通道、10 个 skill） | 已有：全部 | ICSE / FSE Tool Demo、JOSS | 证据负担最低，学术权重也低 | ★★★☆☆ 快速占位 |
| **T7** | **经验报告（短文）：围绕 daemon 重建研发循环** | London Insurance 式：前提反转 → 浮现的 4–5 个实践 → 结果 → 教训（含反面教训）→ 威胁 | 已有：几乎全部 | 弧 1；ICSE-SEIP short / IEEE Software / XP | 被视为「又一篇经验报告」 | ★★★★☆ **最快成文** |
| **T8** | **立场论文：AI 编码的两层——为何氛围编程解不了验证问题** | 15 问题 × 两层覆盖矩阵作为分析框架；主张验证段答案只在软件工厂层成立 | 已有：矩阵、机制。需补：至少一组实证让立场「有牙」 | 弧 4；ICSE NIER / IEEE Software / arXiv cs.SE 立场文 | 愿景文泛滥，需证据锚定 | ★★★☆☆ 可作 T1 的 §2 预印本 |

### 推荐

- **主攻 T1**（旗舰，覆盖最完整的故事弧；期刊/SEIP 口径）。它天然包含 T2 的验证链与 T7 的经验教训，先写 T1 可拆出后两者。
- **若时间有限先写 T7**（2–3 周可成文），把 T1 的 §2 失效模型与 §5 生产证据先发出去占位。
- **若想要「硬」学术论文，走 T2**：消融协议是现成的实验设计，`wo_verify_engine` / `wo_attribution` 两臂直接对应论文主张。
- **T4 独立投 MSR**：度量字典 + 冻结尺注入 + 噪声底线是方法论贡献，与 T1 不抢素材。
- **不建议**单独写 T8：2026 年愿景文已饱和（前一份报告的「范式与综述」簇 15 篇），T8 的内容作为 T1 的 §2 更有力量。

**标题候选（T1）**：
1. *Gates, Not Prompts: An AI-Native SDLC Harness with Zero-LLM Verification, Evidence-Grounded Adjudication, and 600 Self-Hosted SPECs*
2. *Fenix Harness: Relocating Engineering Discipline from Prompts to Executable Gates in Spec-Driven Autonomous Software Delivery*
3. *Discipline Upstream, Determinism Downstream: A Software Factory for AI-Native Development and Its Practice Evidence*

（惯例：主标题一个可记忆的命名或主张 + 副标题列机制与证据；对照 HoH、Loop Engineering、Kitchen Loop 的命名法。）

---

## 4. 旗舰提纲（T1）

> 叙事弧：**前提反转（弧 1）→ 失效模型导出设计需求（弧 2）→ 系统与实现 → 生产证据 → 受控消融（弧 3）→ 不声称什么 → 相关工作**。
> 目标篇幅：会议 10–12 页或期刊 20–25 页；附录承载状态机表、度量字典、复现清单。
> 每节标注：素材来源 / 需补数据 / 图表。

### Abstract（180–220 词，五句模板）
1. 前提：「Traditional SDLC controls assume that writing code is the most expensive step; LLM coding agents collapse that cost and move the bottleneck to human-speed understanding and verification.」
2. gap：「Prevailing responses—prompt discipline, same-agent self-review, manual inspection of large diffs—leave the verdict in the hands of the producer; recent audits find that most agent-authored tests carry weak oracles and that agents stop verifying once they claim completion.」
3. 提出：「We present Fenix Harness, a harness-neutral framework that organizes delivery as an 11-state loop over a spec artifact chain, separating writing, verifying, and adjudicating: an independent verifier executes frozen scenarios through a zero-LLM engine, a judge returns assertion-level attributions with evidence, and deterministic gates, budgets, and circuit breakers bound every repair loop; archived specs are distilled into a knowledge truth source and a daily self-review feeds a gated evolution loop.」
4. 证据：「Over N months the framework has autonomously delivered 629 specs for its own repository (first-pass verification X%, median fast-track delivery Y min, median Z tokens); a preregistered replay ablation on 30 archived specs yields a first-pass rate of 0.85 and scenario retention of 0.907 against a measured noise floor; ablating the zero-LLM engine and four-way attribution costs A and B points.」
5. 边界：「Evidence comes from a self-hosted project and a replay benchmark; we report threats to validity and claim reliability mechanisms, not causal productivity gains.」

### 1. Introduction（1.5 页）
- 1.1 前提反转：经济学前提 → 坍缩 → 瓶颈迁移（why.html 核心命题 + 图 1）。引用 METR RCT、DORA、LinearB、Faros 作外部证据。
- 1.2 真实故事钩子（巴西工程师，一段）→ 引出问题陈述：「How can a development loop keep verification and judgment ahead of generation when generation is nearly free?」
- 1.3 gap：现有回答三类（prompt 自觉 / 同 agent 自评 / 人工审 diff）各自的失效证据（Verification-Stopping Asymmetry、All Smoke No Alarm、LinearB 审查等待）。
- 1.4 「We present Fenix Harness」+ 机制一长句。
- 1.5 贡献列表（C1–C5）：
  - C1 **失效模型**：15 场景 / 3 路径 / 2 层的分类法，附外部与自有证据（§2）
  - C2 **架构**：SPEC 事实源 + 11 态循环 + 写验裁三权分立 + 零 LLM 验证与证据裁决 + 预算熔断 + 知识真相源 + 自进化（§3）
  - C3 **生产证据**：629 自举 SPEC 的交付结果与「门拦住了什么」（§5）
  - C4 **受控消融**：尺子独立原则、冻结尺注入、预算对齐、噪声底线（§6）
  - C5 **诚实边界**：设计张力与不声称清单（§8–9）
- 1.6 章节导航（一段）。

### 2. Background and Failure Model（2 页）
- 2.1 From Copilots to Software Factories：两层模型（氛围编程 / 软件工厂）；表格：两层 × 能解/不能解的问题段。
- 2.2 A Failure Model of AI-Native Development：**表 1**——15 场景 × {传统假设 / 如何被打破 / 外部证据 / 自有证据（fenix 日志或台账）}。三条路径作为分组轴；完备性判据一段（时间/认知/组织）。
- 2.3 Design Requirements（从失效模型导出，R1–R7，每条回指场景编号）：R1 意图必须落盘为可判定工件（D1 D2 B2）；R2 验证者不得接触实现者结论（V3）；R3 「判通过」必须零 LLM、逐断言、附证据（V1 V3）；R4 修复循环必须有上界且检查不可弱化（V3）；R5 环境失败不得伪装为产品缺陷（V1）；R6 知识必须跨会话持久且只留现行规则（B1）；R7 失败必须回流为规则（M1 X2）。
- 图 1 前提反转；图 2 三条路径。

### 3. The Fenix Loop（3 页，系统设计主干）
- 3.1 SPEC Artifact Chain as the Single Source of Truth：proposal / design / specs（Requirement + Scenario）/ tasks（Deliverables 声明）；「聊天只是起草过程」。
- 3.2 An 11-State Machine with No Bypass：合法转移表；产品出问题建模为正常路径（bug-found → fix → re-verify）；**表 2** 状态与转移。
- 3.3 Separation of Writer, Verifier, and Judge：verifier 输入只有 SPEC 与场景集；judge 只读报告；人审推送。图 3 三权分立与打回环。
- 3.4 Zero-LLM Verification：三种 kind（web/api/cli）；BASE_URL 全量改写；就绪探针；**场景冻结**（只设计一次，同一把尺子量到底；变更仅经 admin 裁决 / 人工重置 / 契约迁移）。
- 3.5 Evidence-Grounded Adjudication：verdict 四分类 × 归因四分类；逐失败断言归类；证据级别（支撑 / 待视觉佐证 / 推测）；全推测则不放行；洗白检查。**表 3** 裁决与归因口径。
- 3.6 Budgets, Breakers, and Pseudo-Failure Defenses：三类预算；同缺陷 3 轮熔断；judge 重跑 2/轮 + 5/spec；blocked-env 不判 bug；两级豁免握手；infra 退款；迟到结果丢弃。
- 3.7 Governance and Self-Healing：9 类困境信号 → 严重度分流 → Administrator / Arbiter → 人工；唯一缺省人工门；冻结杀在跑 run + WIP 保全；boot recovery、run sweeper、autostash 回收。
- 3.8 Knowledge Truth Source：归档即蒸馏；能力页（marker / 规则 / 代码锚点 / 溯源）；`_inbox` 折叠；每日体检六类病灶；index-first 消费纪律。
- 3.9 Self-Review → Evolution：每日自省（浪费 / 失误 / 可改进，必含量化证据）→ 进化 Agent 四门复核 → evo-* SPEC → 人工接受。
- 3.10 An Honest Boundary：fast-track 是唯一「实现者即验证者」的通道，准入条件与自动升级；这里同时回应审稿人「你们自己也承认有例外」。
- 图 4 架构分层；图 5 知识蒸馏管线。

### 4. Implementation（0.75 页）
harness 中立 adapter（Claude Code / DSH 双通道，进程边界协议）；文件即状态（STATE.md / verify.yaml / runs）；14 类 Agent 角色 prompt 外置（`agents/*.md`）；Dashboard；代码规模与依赖；Provider 隔离的配置根切换。**表 4** 机制 ↔ 代码锚点（供复现）。

### 5. Production Evidence: Self-Hosting（2.5 页）
- 5.1 Dataset：629 归档 SPEC，时间窗，项目类型分布（full / fast-track；web / cli / api 场景），模型通道。
- 5.2 Delivery Outcomes：**表 5**——终态分布、端到端时长分位、实现轮数分位、token 分位、成本；fast-track 与 full 对照。
- 5.3 What the Gates Caught（**本文最独特的数据**）：各硬门拦截计数——任务书完成度门 / 交付物守卫 / 零变更守卫 / 归因全推测抑制打回 / blocked-env 阻断伪修复 / 洗白检查拒绝 / 声明 lint 拦截。写成「文献只能观测、fenix 可以阻断并计数」的对照（Soei 的 57.8% vs fenix 的拦截率）。
- 5.4 Breakers and Human Escalations：熔断触发分布、告警信号分布、人工处置次数与时长、inconclusive 循环占比。
- 5.5 Knowledge：644 页 / 31 域；蒸馏产率；体检病灶计数（矛盾 / 悬空 / 重复 / 超顶 / ADR / 锚点）；`_inbox` 折叠量。
- 5.6 Evolution：自省条目数 → 立项数 → 接受 / 拒绝 → 归档；复发率。
- 需补数据：见 §8 清单。图 6 SPEC 生命周期时间线（一条 fast-track、一条打回环、一条 blocked）。

### 6. Controlled Replay Ablation（1.5 页）
- 6.1 Protocol：尺子独立原则（被消融机制不得同时是尺子）；Path 2 冻结尺注入；预算对齐双口径；预注册判定规则；非劣性框架；可重复性子研究。
- 6.2 Baseline：45 条有效记录——first_pass 0.85（A 0.83 / R 0.71 / S 1.0）、保持率 0.907、rounds p50 1 / p90 2、墙钟 p50 31 min、tokens p50 5.8M、breaker 0.047；噪声底线 5/6 格一致、保持率组内 SD 0.102 vs 组间 0.300。
- 6.3 Arm Results（P2 完成后填入）：`wo_verify_engine`、`wo_attribution`、`wo_distill`、`wo_regression`、`vanilla_fasttrack`；`agents_v2` 非劣性。
- 6.4 What the Ablation Does and Does Not Show：n=30 × 3 次重复的分辨率下限；二元 verdict 只作粗判；planner-plan 不在重放热路径。
- 图 7 消融设计；**表 6** 臂矩阵与结果。

### 7. Related Work（1 页，按谱系 + Our Differentiation）
- 7.1 Spec-driven development（SDAD、SE 3.0、EPIC、Spec Kit / OpenSpec 系）——差异：fenix 把 spec 做成状态机的输入而非文档模板，并有冻结场景。
- 7.2 Agent harnesses and loop engineering（HoH、Loop Engineering、Kitchen Loop、Meta-Engineering Harness）——差异：零 LLM 执行与门禁、逐断言归因、预算熔断数值化、知识真相源。
- 7.3 Verification oracles and evidence（Verification-Stopping Asymmetry、All Smoke No Alarm、Soei、Execution-Verified）——差异：fenix 把「声明 ≠ 证明」做成机械门并计数。
- 7.4 Agent memory and knowledge（Intent Debt、Stratum、PROJECTMEM）——差异：规则级真相源 + 体检。
- 7.5 Self-evolution（Gödel 机族、PRECEPT、AHE）——差异：进化经 SPEC 流水线与四门立项，人可拒绝。
- 7.6 Governance and accountability（Justifiability、AGM、Governance Conversion）——差异：文件即状态与证据链作为可审计记录。
- 7.7 Our differentiation（一段 + **表 7** 对比：Spec Kit / Kiro / HoH / Loop Eng. / Meta-Eng. / Fenix × 事实源 / 独立验证 / 零 LLM 门 / 归因 / 熔断 / 知识 / 自进化 / harness 中立）。

### 8. Discussion（1 页）
- 8.1 What the evidence supports：可靠性与可审计性机制在生产中运转；门确实拦截了 X 类伪完成。
- 8.2 What it does not：不声称因果生产力；不声称解决 15 问题全部（覆盖矩阵：8 完整 / 7 部分）；不声称可维护性与安全已闭合（台账准入取舍、无扫描器）。
- 8.3 Design tensions：确定性 vs 灵活性（状态机无旁路的代价）；可维护性准入的取舍（对照 Volume-Quality 倒律）；fast-track 例外的必要性；人速环节仍是瓶颈（审批、告警处置）。
- 8.4 Implications：对实践者（把纪律做成门而非 prompt）；对研究者（harness 级度量、消融协议、Oracle 强度门）；对教育（X1 角色重定义）。

### 9. Threats to Validity（0.5 页，按 Cheap Code 三分法）
- Construct：first_pass / retention 是否测到了「可靠」；成本口径。
- Internal：自举项目的开发者即框架作者（governance conversion 的「研究者即参与者」）；配置漂移。
- External：单项目 + 单外部尺（SWE-bench）；跨项目泛化留待第二个项目。
- Reliability：run 间方差（28–36% flaky 的文献背景）与 3 次重复的噪声底线。

### 10. Conclusion（0.4 页）
- 回到前提反转一句；机制一句；数字一句；「纪律从 prompt 搬进可执行门」的 thesis 句；未来工作三点（Oracle 强度门、需求级溯源、纵向回归套件——即前一份报告的 R1 / R2 / R7）。

### Appendices
A. 11 态转移表；B. verdict / 归因口径与证据级别；C. 度量字典（引用 fenix-sdlc-evolution）；D. 复现清单（harness commit、prompt 哈希、config 哈希、模型路由）。

---

## 5. 备选提纲

### 5.1 T2 紧凑提纲（验证与裁决，ICSE/ASE 技术论文，10 页）
1. Introduction——验证停止不对称 + Oracle 弱化 + 自评偏差三个实证锚点；主张「判通过」必须离开生产者。
2. Problem and Failure Model——V1 验证税 / V2 审查绕过 / V3 运动员裁判；导出三条设计需求。
3. Design——冻结场景（防放水）；独立 verifier（输入隔离）；零 LLM 引擎（三 kind，BASE_URL 重写）；逐断言归因与证据级别；熔断与伪失败防线；禁止弱化检查。
4. Study Design——RQ1 有效性（first_pass / 保持率）；RQ2 门效用（硬门拦截了什么）；RQ3 机制归因（消融臂 `wo_verify_engine` / `wo_attribution`）；协议：尺子独立、冻结尺注入、预注册、非劣性。
5. Results——P1 基线 + P2 臂结果 + 门拦截统计。
6. Discussion——Oracle 强度仍是开放问题（引 All Smoke No Alarm）；「约束可验证产物」与 HoH 的呼应。
7. Threats to Validity。
8. Related Work；9. Conclusion。
图表：三权分立图、消融设计图、臂结果表、门拦截表。

### 5.2 T7 紧凑提纲（经验报告，ICSE-SEIP short / IEEE Software，6–8 页）
1. Introduction——经济学前提一句定调；一段项目背景；一段贡献。
2. Context——fenix 项目、自举方式、团队规模、时间窗。
3. Practices That Emerged（4–5 条，各一节）：①SPEC 工件链作单一事实源；②写验裁三权分立与零 LLM 门禁；③预算、熔断与伪失败防线；④归档即蒸馏的知识真相源；⑤每日自省到进化 SPEC。
4. Results——629 SPEC 的终态 / 时长 / 成本表；门拦截统计。
5. Lessons Learned（含反面）：a) 把门做成代码而非 prompt；b) 环境失败必须与产品缺陷分开记账；c) 场景只设计一次；d) fast-track 例外要诚实标注；e) 可维护性准入是未闭合的取舍；f) 人速环节（审批）仍是瓶颈。
6. Threats to Validity——single-case、uncontrolled、author-as-developer。
7. Conclusion。

---

## 6. 语言风格手册（写作时对照）

**摘要句式**
- 第 1 句前提：「Traditional SDLC controls assume that X; LLM coding agents collapse X and move the bottleneck to Y.」
- 第 2 句 gap：「Prevailing responses rely on A, B, and C, which leave Z in the hands of W.」
- 第 3 句提出：「We present Fenix Harness, a harness-neutral framework that organizes…, separates…, executes…, returns…, and bounds….」
- 第 4 句数字：「Over N months…629 specs…; a preregistered replay ablation on 30 archived specs yields 0.85 and 0.907 against a measured noise floor.」
- 第 5 句边界：「Evidence comes from…; we report threats to validity and claim R, not P.」

**命名法**（机制一旦命名，全文大写、首现给定义）
- Frozen Scenarios（场景冻结）· Independent Verifier（独立验证器）· Zero-LLM Gates（零 LLM 门禁）· Evidence-Grounded Adjudication（证据裁决）· Assertion-Level Attribution（逐断言归因）· Pseudo-Failure Defenses（伪失败防线）· Budget Breakers（预算熔断）· Knowledge Truth Source（知识真相源）· Gated Evolution（门控进化）· Human Push Gate（人工推送门）
- 避免与既有术语撞车：HoH 的「Harness-of-Harness」、Loop Engineering 的「Six-Part Loop Contract」、Kitchen Loop 的「Unbeatable Tests」不要复用。

**对冲与否定边界**
- 「early evidence」「design-and-experience study」「a self-hosted case and a replay benchmark」
- 「The claim is not that agents cannot verify their own work in general. The claim is narrower: in a loop where the producer's claim ends verification, nothing bounds the cost of being wrong.」
- 「We claim reliability mechanisms, not causal productivity gains.」

**数字与表格**
- 每个数字带 N= 与时间窗；分位数用 p50 / p90；比例保留两位小数（0.85、0.907）；消融差值带 CI。
- 表 1 失效模型、表 5 生产结果、表 6 消融是三张「审稿人先看」的表，先做。

**禁忌**
- 不用营销词（「唯一」「领先」「完美」）——改用「we find no equivalent in the compared platforms [引用姊妹篇对标]」。
- 不把自举数据说成「productivity gain」。
- 不省略 fast-track 例外与可维护性取舍——审稿人会从覆盖矩阵的「缺口说明」列里找到它们。

---

## 7. 与前一份报告的衔接

前一份报告（`2026-12-31-arxiv-ai-native-sdlc-vs-fenix.md`）的产出可直接复用：
- §6「fenix 已解决 / 领先的问题（可引用的学术支撑）」→ 本文 §7 Related Work 的 Our Differentiation 与 §2.2 的「外部证据」列。
- §7 的 R8「行为元组溯源」→ 本文 §4 复现清单与 §9 Reliability 威胁的前置条件；建议在投稿前落地，否则 Threats 要写「prompt/config 版本未逐 SPEC 绑定」。
- §8.A 的「挖掘自有档案」→ 本文 §5 生产证据的数据来源；§8.D 的 E2/E3 实验 → 本文 §6 的可选补充。

---

## 8. 数据准备清单（投稿前必须补齐）

| # | 数据 | 来源 | 用于 | 难度 |
|---|---|---|---|---|
| D1 | 629 归档 SPEC 的终态 / 时长 / 轮数 / token / 成本分布（full vs fast-track 分层） | `spec/archive/*/.spec.yaml` + `STATE.md` 历史 + `.fenix/cost/` | §5.2 表 5 | 低（脚本聚合） |
| D2 | 硬门拦截计数：完成度门 / 交付物守卫 / 零变更守卫 / 全推测抑制 / blocked-env 阻断 / 洗白拒绝 / 声明 lint | `.fenix/logs/fenix-harness.log`、`admin_alerts.json`、run 记录 | §5.3（最独特） | 中（需稳定日志格式回溯） |
| D3 | 熔断与人工升级分布 | `admin_alerts.json` signal_type、`restart_history.jsonl`、`escalation_chain_state.json` | §5.4 | 低 |
| D4 | 知识页数 / 蒸馏产率 / 体检病灶计数 / `_inbox` 折叠量 | `spec/knowledge/`、`knowledge_audit_report.md`、`knowledge_audit_state.json`、`log.md` | §5.5 | 低 |
| D5 | 自省条目 → evo 立项 → 接受/拒绝 → 复发 | `.fenix/todo.md` 历史、`evo-*` 归档、evolution run 产物 | §5.6 | 中 |
| D6 | P2 消融臂结果（至少 `wo_verify_engine`、`wo_attribution`） | fenix-sdlc-evolution P2 | §6.3 | 高（需跑实验，约 $X） |
| D7 | 第二个项目的同口径数据 | 本仓库 fenix-sdlc-evolution（已由 fenix 驱动） | §9 外部效度 | 中 |
| D8 | 每 SPEC 的 provenance（模型 / prompt 哈希 / 配置哈希） | 需落地 R8 | §4 / 附录 D | 中 |
| D9 | 覆盖矩阵的「自有证据」列：15 场景各自在 fenix 日志/台账里的实证 | D2–D5 派生 | §2.2 表 1 | 中 |
| D10 | 图 1–7 的制图 | why.html 已有可复用的视觉语言 | 全文 | 中 |

**建议写作顺序**：先做 D1–D4（纯脚本聚合，一周内）→ 写 §2 与 §5 → 做 D6（并行跑 P2）→ 写 §6 → 补 §7–9 → 摘要最后写。T7 可在 D1–D4 完成后两周内成文先投。

