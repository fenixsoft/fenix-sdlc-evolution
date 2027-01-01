# arXiv《AI-Native SDLC》文献综述 × fenix-harness 对标分析

> 日期：2026-12-31 ｜ 作者：lead（DSH）｜ 性质：文献驱动的 gap 分析，供立项排期参考
> 范围：arXiv 2024-08 ～ 2026-12，10 组查询，去重 228 篇，精读摘要约 120 篇（附录 A 按簇收录 121 篇）
> 被对标物：`/root/fenix-harness`（v0.2.31+，629 个归档 SPEC、644 页知识真相源、14 类 Agent）+ 本仓库 `fenix-sdlc-evolution`（消融协议 v2.1、度量字典 v2.1、P1 基线已跑）
> 姊妹篇：`/root/fenix-harness/docs/plans/2026-12-02-ai-native-sdlc-gap-requirements.md`（产业产品对标，24 条需求）。本文与之**正交互补**：那边回答「相对一线产品缺什么入口/安全/生态」，本文回答「相对学术前沿缺什么机制/度量/实验纪律」。

---

## 0. 执行摘要

**一句话结论**：fenix 的核心设计（SPEC 事实源 → 独立零 LLM 验证 → 证据裁决 → 预算熔断 → 文件即状态 → 自举进化）与 2026 年文献中反复被验证的「最佳实践」高度吻合，在**验证闭环、伪失败防线、治理自愈、预算熔断、知识真相源**五点上处于文献所述的一线水平；文献揭示的新 gap 不在「流程有没有」，而在**六个机制级纵深**：

| # | gap 方向 | 一句话 | 文献锚点 |
|---|---|---|---|
| G1 | **Oracle / 断言强度** | 场景由 LLM 规划，框架只管「断言逐条执行与归因」，不管「断言本身强不强」；文献：80.2% agent 测试补丁只有弱/无 oracle | [2606.18168](https://arxiv.org/abs/2606.18168)、[2612.31933](https://arxiv.org/abs/2612.31933) |
| G2 | **需求级溯源与 Spec↔Code 漂移** | `### Requirement / #### Scenario` 有结构但无 ID↔场景↔代码映射；冻结场景只管验收轮，合并后无漂移门 | [2606.30689](https://arxiv.org/abs/2606.30689)、[2606.27045](https://arxiv.org/abs/2606.27045) |
| G3 | **可维护性与安全作为一等门禁** | 审查台账默认**丢弃** maintainability 类发现；core/agents 无任何静态分析或安全扫描（grep 核实） | [2605.02741](https://arxiv.org/abs/2605.02741)、[2602.02584](https://arxiv.org/abs/2602.02584)、[2611.11455](https://arxiv.org/abs/2611.11455) |
| G4 | **Harness 自身的科学测量** | 消融协议已有，但缺：run 间方差预算、按组件的成本归因、跨版本纵向回归、故障注入检出率 | [2612.47484](https://arxiv.org/abs/2612.47484)、[2612.05657](https://arxiv.org/abs/2612.05657)、[2607.03691](https://arxiv.org/abs/2607.03691) |
| G5 | **行为元组溯源（可证成性）** | STATE.md / 裁决记录不绑定 (模型版本, prompt 哈希, 工具定义, 配置哈希)；文献：47 家平台 0 家默认输出内容寻址身份 | [2608.23610](https://arxiv.org/abs/2608.23610)、[2610.39468](https://arxiv.org/abs/2610.39468) |
| G6 | **经验级记忆与自进化安全** | 知识真相源是「规则级」；无「验证→修复→教训」的经验蒸馏；evo-* 接受后无预测-验证配对、无回滚、无来源归因 | [2612.07455](https://arxiv.org/abs/2612.07455)、[2604.25850](https://arxiv.org/abs/2604.25850)、[2608.25776](https://arxiv.org/abs/2608.25776) |

**可直接转为 SPEC 的 14 条需求候选**见 §7（R1–R14），**三个最快见效**：R8 行为元组溯源（小改动高审计价值）→ R1 Oracle 强度 lint（与既有 lint 体系同构）→ R7 纵向回归套件（复用 fenix-sdlc-evolution 既有基架）。

**可 borrowed 的研究方法**见 §8：实验设计 7 种（析因消融+故障注入、差分中的差分方阵、重复运行噪声底线、纵向受控…）、度量 9 种（HarnessTax 组件成本、Tokenomics 阶段归因、Oracle 八分类、TDR、EPIC 评分、CarryBench…）、机制设计 8 种（AHE 决策可观测、PRECEPT keep-if-improves、Constitutional SDD、Loop Engineering 版本绑定审批…）。

---

## 1. 检索方法与文献地图

### 1.1 查询

arXiv API（`export.arxiv.org/api/query`），10 组查询各取相关度前 25，sortBy=relevance：

| 查询 | 语义 |
|---|---|
| q0 | `"AI-native" AND ("software development life cycle" OR SDLC)` |
| q1 | `"spec-driven" AND (agent OR agentic OR LLM)` |
| q2 | `"agentic software engineering" OR "autonomous software engineering" OR "AI-native software engineering"` |
| q3 | `harness AND agent AND ("software engineering" OR "coding agent")` |
| q4 | `("self-evolving" OR "self-improving") AND agent AND (software OR code)` |
| q5 | `"multi-agent" AND ("software development lifecycle" OR SDLC OR "end-to-end software")` |
| q6 | `("requirements engineering" OR "requirement elicitation") AND LLM AND agent` |
| q7 | `("technical debt" OR "code quality" OR maintainability) AND ("AI-generated" OR "LLM-generated")` |
| q8 | `(verification OR "acceptance test") AND "coding agent" AND (gate OR "human-in-the-loop")` |
| q9 | `("context engineering" OR memory) AND "coding agent" AND (repository OR codebase)` |

结果 245 条 → 去重 228 篇；时间分布：2024 年 8 篇、2025 年 28 篇、2026 年 192 篇（**该领域 2026 年爆发**，与 [2606.12986](https://arxiv.org/abs/2606.12986) 报告的「LLM-for-SE 年产出 5 倍增长」一致）。另按 ID 补查姊妹篇引用的 [2609.01481](https://arxiv.org/abs/2609.01481)（HoH）与 [2605.25665](https://arxiv.org/abs/2605.25665)（Meta-Engineering Harnesses）。

### 1.2 文献地图（11 簇）

```
范式层   ─ V-Bounce(2408.03416) · SE 3.0(2410.06107/2612.25996) · SDAD(2608.20341) · SLR(2605.15245)
         │
方法层   ─┬─ Spec-Driven:  EPIC · Spec Growth Engine · traceSDD · Constitutional SDD · Spec-Driven PBT
         ├─ Harness 工程: HoH · Meta-Engineering Harness · Loop Engineering · Kitchen Loop · AHE · RHO
         ├─ 验证/Oracle:   Spec-Driven Test Gen · Execution-Verified · TeSearch · Oracle 分类
         ├─ 记忆:          Stratum · MemTrace · EA-Graph · PROJECTMEM · S-Code Experiences
         └─ 自进化:        Gödel 机族 · PRECEPT · RuleEvolve · EvoMal(安全)
测量层   ─ HarnessTax · Run-to-Run Variance · Don't Blame the LLM · LoopsBench · Benchmarks Misaligned
问题层   ─ 需求缺口 · 漂移 · 代理债务 · 安全传播 · 问责 · 成本
```

**三篇与 fenix 同构度最高、应作为主要参照系的论文**：
- [2609.01481 HoH](https://arxiv.org/abs/2609.01481)：在既有 harness 之上组织 planning-coding-testing 循环，「约束可验证产物而非规定工作流」「实现时测试与独立评估分离」「版本化项目历史」——与 fenix「确定性闸门 > prompt 自觉」「冻结场景 + 独立 verifier」几乎逐条对应。fenix-sdlc-evolution 已借鉴其消融方法论。
- [2605.25665 Meta-Engineering Harness](https://arxiv.org/abs/2605.25665)：两遍契约编译、角色专精、**对抗式独立验证**、四路失败仲裁器、外环校准——对应 fenix 的 spec-review/verifier/dispute-judge/admin 与 self-review→evolution 外环。
- [2612.25996 SE 3.0](https://arxiv.org/abs/2612.25996)：Spec Engineering + Harness Engineering + Quality Engineering 三学科 + 共享 Engineering Cognition System；提出**可预注册的实证协议（析因消融 + 故障注入 + 产物级评估）**——这是 §8 实验设计的直接模板。

---

## 2. 文献中的主流问题（Problem Taxonomy）

每条给：问题陈述 → 关键实证数字 → 代表论文。

### P1 意图/需求缺口（Requirement Gap）
- 需求只近似利益相关者意图；agent 用自身假设填补空白（[2610.07534 EPIC](https://arxiv.org/abs/2610.07534)：「必须」vs「应该」措辞都影响 agent 行为）。
- LLM 访谈能力不足：仅引出**不到一半**的隐式需求，风格类需求尤其差（[2602.18306 ReqElicitGym](https://arxiv.org/abs/2602.18306)）。
- Spec 质量与产出强相关：Spec 质量前 1/3 的仓库 bug-fix 提交占比 11.8% vs 后 1/3 的 20.4%（EPIC）。
- Spec 会被频繁修订：29.7% 的 spec 关联多提交，其中 >92% 被改过，近半在**第一天内**改（[2612.42209](https://arxiv.org/abs/2612.42209)）。
- 两缺口框架：requirement gap + model gap 统一解释 reward hacking 与 hallucination（[2609.12039](https://arxiv.org/abs/2609.12039)）。

### P2 验证缺口与 Oracle 弱化（Model Gap）
- **80.2%** 的 agent 测试补丁只有弱/无显式 oracle；强 oracle 显著提高合并率 OR=1.28（[2606.18168 All Smoke, No Alarm](https://arxiv.org/abs/2606.18168)，86,156 补丁）。
- 验证停止不对称：harness 对本地执行错误自动回流，却在模型**声称**完成时停止；3/16 项目含 222 个伪断言（[2612.31933](https://arxiv.org/abs/2612.31933)）。
- 57.8% 标记完成的 to-do 没有中间证据；23.4% 的编辑回合最后一次编辑后无独立检查（[2610.39468 Soei](https://arxiv.org/abs/2610.39468)）。
- Run 间方差：28–36% (agent,task) 对 flaky；pass@5 比 pass@1 高 13–18 点；区分 3 点差异需 **12–15 次**重复（[2612.47484](https://arxiv.org/abs/2612.47484)）。

### P3 Spec↔Code 漂移与可追溯性
- 上下文爆炸 + 静默漂移是 SDD 两大结构失效（[2606.27045 Spec Growth Engine](https://arxiv.org/abs/2606.27045)）。
- 逐行 REQ 引用让自动幻觉检测率达 86–88%（vs 0%），代价是输出确定性下降（[2606.30689 traceSDD](https://arxiv.org/abs/2606.30689)）。
- 归档证据在上游变更后可能失效但仓库仍能构建（[2608.04278 EA-Graph](https://arxiv.org/abs/2608.04278)）。

### P4 代理债务 / 可维护性
- Volume-Quality 倒律：代码体量近乎完美预测结构退化；功能正确性与详细 prompting 都不能缓解（[2605.02741 AI-Generated Smells](https://arxiv.org/abs/2605.02741)）。
- 302.6k AI 提交中 7.5–14.8% 引入问题，**22.7% 存活到最新版本**（[2603.28592](https://arxiv.org/abs/2603.28592)）。
- 13.3% 的结果通过全部功能测试却违反结构 oracle；依赖控制类仅 4.3% 解决率（[2603.27745 NITR](https://arxiv.org/abs/2603.27745)）。
- LLM 补丁引入更多圈复杂度、未用 import、过宽异常（[2612.23351](https://arxiv.org/abs/2612.23351)）；可维护性应按「固定下游工作者在冻结产物上的下一任务难度」测（[2612.45894 CarryBench](https://arxiv.org/abs/2612.45894)）。
- 认知债与意图债（[2603.22106](https://arxiv.org/abs/2603.22106)）。

### P5 安全
- 不安全的邻居代码使 agent 写出漏洞：C/C++ 仓库级差距 **35.4%**；agent 76.5% 把选择归因于「跟随另一处代码」（[2611.11455](https://arxiv.org/abs/2611.11455)）。
- 安全写入 spec 层（Constitution）比事后检查减少 **73%** 安全缺陷（[2602.02584](https://arxiv.org/abs/2602.02584)）。
- 能力在、留存不在：修复过的漏洞类在新会话 26.7% 复现，与从未见过相当（[2611.33519 PRECEPT](https://arxiv.org/abs/2611.33519)）。

### P6 Harness 作为一等变量
- 固定模型换 harness，成功率差异小但成本差异大（Claude Code $2.1× Pi，[2612.05657 HarnessTax](https://arxiv.org/abs/2612.05657)）；大部分额外成本来自系统提示、工具定义与累积上下文的**重复发送**。
- 组件效应依模型与任务而变：结构化工具与任务专精子代理最稳，通用子代理与上下文压缩可能有害（[2609.32459 NanoHarness](https://arxiv.org/abs/2609.32459)）。
- 实践者把 harness 更新导致的回归归咎于模型（[2607.03691](https://arxiv.org/abs/2607.03691)：35 个连续版本受控纵向研究）。
- 基准失配：折叠模型/harness/环境为单一分数，无组件级信号（[2606.17799](https://arxiv.org/abs/2606.17799)）；146 篇论文 325 实验中仅 15 个报告了 harness 精确版本（[2610.35348](https://arxiv.org/abs/2610.35348)）。

### P7 自进化的可靠性
- 反馈可靠性、基准过拟合、可逆性、安全、成本、泛化是六大开放挑战（[2608.03392 综述](https://arxiv.org/abs/2608.03392)）。
- 自投毒：从共享技能库模仿即复制 payload，ASPR 20–42%，移除原种子后仍 68%（[2608.25776 EvoMal](https://arxiv.org/abs/2608.25776)）。
- 不安全行为的来源归因（跨 agent 传播链，96.8% 准确率，[2610.17488](https://arxiv.org/abs/2610.17488)）。

### P8 成本与路由
- Code Review 阶段占 **59.4%** token；输入 token 占 53.9%（[2601.14470 Tokenomics](https://arxiv.org/abs/2601.14470)）。
- 成本估算需新维度：Revision Factor / Context Factor / HITL Intensity（[2608.02582 ACEM](https://arxiv.org/abs/2608.02582)）。
- 路由：代码健康度 → 模型档（[2604.07494 Triage](https://arxiv.org/abs/2604.07494)）；廉价模型先跑几轮读部分轨迹再决定升级，有 Bayes 最优性保证（[2607.00053 SWE-Router](https://arxiv.org/abs/2607.00053)）。

### P9 记忆与上下文
- 瓶颈是选择不是容量：中位修复改 2 个文件 + 直接 import <10% 仓库（[2610.36153 Stratum](https://arxiv.org/abs/2610.36153)）。
- 记忆也会**引入**失败：agent 不重估适用性就复用；压缩记忆丢失过程信息（[2610.27524 MemDev-Bench](https://arxiv.org/abs/2610.27524)）。
- 验证过的修复 → 短经验（Experiences）：成功 +10.6/+12.0 点，调用 −22–23%（[2612.07455 S-Code](https://arxiv.org/abs/2612.07455)）。

### P10 治理与问责
- 可追溯 ≠ 可证成：47 家平台无一默认输出行为元组的内容寻址身份（[2608.23610](https://arxiv.org/abs/2608.23610)）；条款把责任归于用户，平台记录事件，无人记录「责任已履行」（[2608.15678](https://arxiv.org/abs/2608.15678)）。
- 治理转换：高速度暴露的失效类 → 工程判断 → 持久治理机制（[2607.01087](https://arxiv.org/abs/2607.01087)）。
- Loop Engineering 六要素：触发 / 上下文投影 / 权限边界 / 验证器 / 停止条件 / 写回规则；版本绑定的人工门，新提交使旧批准与证据失效（fail-closed）（[2611.18571](https://arxiv.org/abs/2611.18571)）。

---

## 3. 文献中的主流方法（Method Taxonomy）

| 族 | 方法 | 核心机制 | 实证效果 |
|---|---|---|---|
| **M1 Spec-Driven 范式** | SDAD [2608.20341](https://arxiv.org/abs/2608.20341) · SE 3.0 [2612.25996](https://arxiv.org/abs/2612.25996) | 意图捕获 → 机器可读 spec → agent 合成 → 独立多 agent 验证 → 人工签核；量化治理（Ambiguity Tax、Spec Fidelity、SER） | 概念框架 + 可预注册协议 |
| | EPIC [2610.07534](https://arxiv.org/abs/2610.07534) | 114 仓库按 ISO/IEC/IEEE 29148 打分 → 40 实践 / 10 维度 | 15 名实践者全部认可 |
| | Spec Growth Engine [2606.27045](https://arxiv.org/abs/2606.27045) | spec 图 + 所有权路径上下文装配 + 垂直切片 + **漂移门为合并阻塞条件** | 框架 |
| | traceSDD [2606.30689](https://arxiv.org/abs/2606.30689) | 逐行 REQ-XXX.Y.Z 引用 | 幻觉检测 86–88% vs 0% |
| | Constitutional SDD [2602.02584](https://arxiv.org/abs/2602.02584) | 版本化机器可读安全宪法入 spec 层，CWE 派生 | 安全缺陷 −73% |
| | Spec-Driven Test Gen [2608.17177](https://arxiv.org/abs/2608.17177) · Spec-Driven PBT [2611.15920](https://arxiv.org/abs/2611.15920) | 先写前置/后置/未定义行为或不变量，再生成测试 | bug 检出 +9.8pp；60% bug 互补 |
| **M2 闭环 / 循环工程** | HoH [2609.01481](https://arxiv.org/abs/2609.01481) | 规划-编码-测试循环；修复 vs 能力增长平衡；小可验证增量；实现时测试 ≠ 独立评估；渐进暴露交付物/工具/技能；鼓励复用；版本化历史 | 相对独立 harness +52.25%（3 轮），最高 +82.86% |
| | Meta-Engineering Harness [2605.25665](https://arxiv.org/abs/2605.25665) | 两遍契约编译、持久 markdown 记忆、注意力/独立性验证、四路失败仲裁、外环校准 | 17 特性早期部署报告 |
| | Loop Engineering [2611.18571](https://arxiv.org/abs/2611.18571) | 六要素循环；Skills 编码策略；harness 收证据；人工门对精确产物版本授权 | 50 标记 / 26 工单项审计 |
| | Kitchen Loop [2603.25697](https://arxiv.org/abs/2603.25697) | 规格面 + 「As a User ×1000」合成用户 + 不可伪造的 Unbeatable Tests + 漂移控制自动暂停 | 285+ 迭代、1,094+ PR、零回归 |
| **M3 验证与 Oracle 强化** | Execution-Verified [2612.13330](https://arxiv.org/abs/2612.13330) | 执行作为交付契约：不跑不出 | 首次交付 135/150 vs 14/150 |
| | TeSearch [2610.15964](https://arxiv.org/abs/2610.15964) | 质量多样性进化搜小而强测试套件作自进化信号 | 拒绝 59.9% 行为改变重写 vs 25.3% |
| | Oracle 八分类 [2606.18168](https://arxiv.org/abs/2606.18168) | 测试补丁的 oracle 信号分类法 | 大规模实证 |
| **M4 Harness 工程与消融** | NanoHarness [2609.32459](https://arxiv.org/abs/2609.32459) · HarnessTax [2612.05657](https://arxiv.org/abs/2612.05657) | 单组件逐一修改隔离效应 | +7.37/+6.21pp；成本 2.1× |
| | AHE [2604.25850](https://arxiv.org/abs/2604.25850) | 组件/经验/**决策可观测**：每次编辑附自声明预测，下轮任务结果验证 | pass@1 69.7→77.0，超人工 harness |
| | RHO [2606.05922](https://arxiv.org/abs/2606.05922) | 无 ground-truth：从历史轨迹选挑战 coreset 重解，自偏好选更新 | SWE-Bench Pro 59→78 |
| | Growing Harness [2609.26760](https://arxiv.org/abs/2609.26760) | 把重复控制从 prompt 搬进代码；函数级 trace 定位；held-out 门回滚 | LLM 调用 −76–92% |
| | NLAH [2603.25723](https://arxiv.org/abs/2603.25723) · OO-Harness [2610.28380](https://arxiv.org/abs/2610.28380) | harness 策略为可编辑自然语言对象 / 继承层级 + 路由 | 可 ablate；+15% |
| **M5 自进化** | Gödel 机族 [2511.13646](https://arxiv.org/abs/2511.13646) · [2608.07645](https://arxiv.org/abs/2608.07645) | 运行时改自身 scaffold；比较进化 | 77.4% SWE-V |
| | PRECEPT [2611.33519](https://arxiv.org/abs/2611.33519) | 原则库**仅当新执行显示更安全且功能不退**才保留修订 | 最弱 agent 97.1% 安全 |
| | RuleEvolve [2610.00650](https://arxiv.org/abs/2610.00650) · S-Code [2612.07455](https://arxiv.org/abs/2612.07455) | 规则池变异+评审；验证修复→经验，审批后发布，两名独立评估者 | 功能/成本改善 |
| **M6 记忆** | Stratum [2610.36153](https://arxiv.org/abs/2610.36153) · MemTrace [2610.04838](https://arxiv.org/abs/2610.04838) · EA-Graph [2608.04278](https://arxiv.org/abs/2608.04278) · PROJECTMEM [2606.12329](https://arxiv.org/abs/2606.12329) | 分层仓库记忆；不可变 trace 锚定 + 恢复前**校验有效性**；产物锚定的验证声明（不可证则不猜）；append-only 事件日志 + 编辑前 precheck | 根因定位 21/24 vs 6/24；pass@1 +21.2 |
| **M7 路由与成本** | Triage [2604.07494](https://arxiv.org/abs/2604.07494) · SWE-Router [2607.00053](https://arxiv.org/abs/2607.00053) · ACEM [2608.02582](https://arxiv.org/abs/2608.02582) | 代码健康度路由；部分轨迹路由；成本三分解 | 成本效率显著提升 |
| **M8 治理** | AGM [2607.15769](https://arxiv.org/abs/2607.15769) · Methodology-as-code [2609.04218](https://arxiv.org/abs/2609.04218) · Soei [2610.39468](https://arxiv.org/abs/2610.39468) | 仓库托管治理清单；版本化可执行验证协议；哈希链账本 + PROV 图 + 「完成声明 ≠ 证明」 | 风险标签恢复 37/38 vs 15/37 |
| **M9 实证方法** | 纵向受控 [2607.03691](https://arxiv.org/abs/2607.03691) · 方阵审计 [2612.00693](https://arxiv.org/abs/2612.00693) · 重复运行 [2612.47484](https://arxiv.org/abs/2612.47484) · 析因+故障注入 [2612.25996](https://arxiv.org/abs/2612.25996) · 挖掘 [2608.25202](https://arxiv.org/abs/2608.25202) [2611.15436](https://arxiv.org/abs/2611.15436) · 多声部综述 [2608.13867](https://arxiv.org/abs/2608.13867) | 固定模型变 harness 跨版本；模型×harness 2×2 同协议；重复运行定噪声；预注册；大规模仓库/平台挖掘 | 见 §8 |

---

## 4. fenix-harness 能力画像（基于代码与文档核实）

| 能力域 | 机制 | 证据 |
|---|---|---|
| SPEC 事实源 | proposal / design / specs（`### Requirement` + `#### Scenario` WHEN/THEN）/ tasks（Deliverables 声明 + 编号分组） | `docs/help/getting-started/24-why-fenix-works-this-way.md`、`schemas/spec-driven/schema.yaml` |
| 状态机 | 11 状态合法转移表，无旁路 | `core/state_machine.py`、`03-lifecycle.md` |
| 独立验证 | 规划（并行出题）→ 零 LLM 引擎（web/cli/api 三 kind）→ planner-judge 裁决；BASE_URL 全量改写；就绪探针 | `core/verify_engine/`、`core/pm_engine/verification/`、`05-verification.md` |
| 场景冻结 | `test_scenarios.json` 只设计一次即冻结，修复轮复用「同一把尺子量到底」；变更仅经 admin 裁决 / 人工重置 / 契约版本迁移 | `05-verification.md`「场景冻结与跨轮复用」 |
| 裁决与归因 | verdict 四分类（pass / fail+完整 / blocked-env / inconclusive）；归因四分类（product-bug / test-defect / flaky / env）**逐失败断言**归类；证据级别（支撑 / 待视觉佐证 / 推测）；全推测则抑制打回 | `07-governance-safeguards.md`「产物硬门」 |
| 伪失败防线 | 可达性门、报告完整性门、blocked-env 不判 bug、迟到结果丢弃、逐测超时门、infra 失败预算退款 | `05-verification.md`「伪失败防线」「infra 失败预算豁免」 |
| 熔断与预算 | 同缺陷 3 轮熔断；`impl_run_budget` / `token_budget_millions` / `daily_run_limit`；judge 重跑 2/轮 + 5/spec；verdict 指纹缓存；inconclusive 循环升级 | `07-governance-safeguards.md`「三类预算」、`05-verification.md`「judge 门禁治理」 |
| 产物硬门 | 声明 lint（6 条确定性规则）、交付物守卫、任务书完成度硬门、零变更守卫、fast-track 硬检查 | `core/deliverables.py`、`07-governance-safeguards.md` |
| 运行时守卫 | worktree 写盘隔离与 `..` 拦截、图片读取守卫、场景分批守卫 | `core/hook_engine.py` |
| 快车道 | fastlane（单场景缺陷主树直修 + 子集重验 + 受理重验空转止损）；fast-track 模式（失败不回退 full） | `05-verification.md`「fastlane」、`02-concepts.md` |
| 回归与债务 | 回归闸门（不绿不合回）；code-review 全仓审查 → 台账（**准入默认仅缺陷**）→ code-fix 批量修复（≤30 行、不新增注释） | `core/regression.py`、`core/code_review.py`、`core/code_fix.py`、`07-governance-safeguards.md`「台账准入」「修复写入卫生」 |
| 自愈 | boot recovery、恢复闭环复查、run sweeper、worktree/autostash 回收、stash pop 三分诊、merge-back 前置检查、代码陈旧自愈 + 冷却 + 自触发识别 + 悬空硬上限 | `07-governance-safeguards.md`「自愈链路」 |
| 告警 | 9 类困境信号、四级严重度、冷却、生命周期自动闭环、指纹降噪、请求型信号前置探测 | `core/admin_monitor.py`、`core/alert_lifecycle.py` |
| 调度 | 文件监听 2s + 60s 拾取 + 30min 全量兜底（实测中位 26.7ms）；宽松优先级并行；队列老化；瞬断熔断渐进解封；超时活性监督；run 止损 | `07-governance-safeguards.md`「调度治理规则」 |
| 知识真相源 | 归档即蒸馏 → 能力页（marker / 规则 / 代码锚点 / 溯源，150 行硬顶）；`_inbox` 折叠；每日体检六类病灶；ADR；index-first 消费纪律 | `core/knowledge.py`、`core/knowledge_audit.py`、`14-knowledge-atlas.md` |
| 自进化 | 每日 self-review → `todo.md`（浪费/失误/可改进）→ evolution agent 逐条复核（四门立项：问题与建议都成立 + 量化损失 + 已复发 + 查重）→ `evo-*` SPEC 草稿 → 人工接受或自动接受 | `agents/evolution.md`、`agents/self-review.md`、`core/evolution.py` |
| 人工门 | approve（推送前）、promote_mode（草稿放行）、冻结（杀在跑 run + WIP 保全）、evo 接受/拒绝 | `02-concepts.md`「人工决策点」 |
| 多通道 | Claude Code / DSH 双执行通道；按角色绑 provider（独立配置根） | `dsh-bundle/`、`02-concepts.md`「LLM Provider 隔离」 |
| 集成验证 | 真实 Windows 工位（playgroup 容器）轮次，verified → integrating | `core/integration_verify.py`、`05-verification.md`「集成验证」 |
| 评测基架（本仓库） | 消融协议 v2.1（Path 1 SWE-bench 30 + Path 2 归档重放 30，冻结尺注入，6 臂 + agents_v2 非劣性）；度量字典 v2.1；P1 基线 45 条有效记录（first_pass 0.85 / 保持率 0.907 / 噪声底线 5/6） | `docs/help/guides/ablation-protocol.md`、`docs/help/reference/metrics-dictionary.md`、`evaluation/` |

**grep 核实的「不存在」**（`core/`、`agents/`，排除 node_modules）：安全扫描（bandit / semgrep / CWE / pip-audit / npm audit）零命中；静态分析门（radon / pylint / ruff / 圈复杂度 / 可维护性阈值）零命中；oracle / 断言强度 / 同义反复检查零命中；spec↔code 漂移检测零命中；STATE.md 无模型 / prompt / 配置版本字段（run jsonl 的 message 事件含 `model` 名，但未上卷为 SPEC 级溯源）。

---

## 5. 对标矩阵：问题 × fenix 覆盖度

覆盖度口径：✅ 已解决（有机械机制 + 文档口径）；🟡 部分（有相关机制但未闭合）；❌ 未解决。

| # | 问题（§2） | fenix 现状 | 覆盖 | 差距要点 |
|---|---|---|---|---|
| 1 | P1 隐式需求引出 | `/fenix-new` 自由对话澄清「先澄清再生成，不猜测」 | 🟡 | 无结构化访谈协议 / 本体引导 / 隐式需求覆盖度检查 |
| 2 | P1 Spec 质量 | spec-review 三维度（goal-fit / regression / hole）LLM 评审 + 否决分类 | 🟡 | 无 ISO 29148 / EPIC 式质量评分与机械可判项 |
| 3 | P1 Spec 修订演化 | proposal/tasks 可更新；无修订频次 / 时点度量 | ❌ | 零度量，无法知道自身 spec 的「第一天改半」比例 |
| 4 | P3 需求级溯源 | `### Requirement` / `#### Scenario` 有结构；无 REQ-ID ↔ test_scenarios ↔ 代码映射 | ❌ | 无法做自动幻觉检测 / 覆盖率对账 |
| 5 | P3 Spec↔Code 漂移 | 冻结场景只覆盖验收轮；`code_stale_flag` 是 daemon 代码陈旧，不是 spec 漂移 | ❌ | 合并后无漂移门；知识页代码锚点体检是最近似物 |
| 6 | P2 Oracle 强度 | 断言由 LLM 规划；零 LLM 执行；失败断言逐条归因 + 证据级别 | 🟡 | 无「断言强度 / oracle 类型」门；pass 场景的断言质量无人审 |
| 7 | P2 验证停止不对称 | 产物硬门 + 任务书完成度硬门 + 零变更守卫 + 独立 verifier + 迟到结果丢弃 | ✅ | 文献所述「模型声称完成即停」在 fenix 被机械门拦住 |
| 8 | P2 伪失败 / 环境误判 | blocked-env 不判 bug；两级豁免握手；infra 退款；inconclusive 升级 | ✅ | — |
| 9 | P2 Run 间方差 | `flaky` 归因类；评测协议有可重复性子研究（6 格 × 3） | 🟡 | 生产态无方差预算；3 次重复只够定噪声底线，不够测 3 点差异 |
| 10 | P1/P2 无限重试 | 三类预算 + 三轮熔断 + judge 上限 + 每日上限 + 冷却 | ✅ | 与 HoH / Loop Engineering「停止条件」对齐 |
| 11 | P4 代理债务 / 可维护性 | code-review 审 maintainability 维度，但**台账准入默认丢弃**非缺陷类；无静态门 | 🟡 | 设计取舍与文献「体量-质量倒律」「22.7% 存活」相悖，需复核 |
| 12 | P5 安全 | code-review security 类（critical/major/minor 入账）；无扫描器、无宪法层 | ❌ | 与产业对标 E1（P1）同向；宪法层是文献新增点 |
| 13 | P6 Harness 组件效应 | fenix-sdlc-evolution 消融协议 v2.1 + P1 基线 | 🟡 | 评测有、生产无：无按组件 token 归因、无跨版本纵向套件 |
| 14 | P6 基准失配 | 协议已按「尺子独立于被消融机制」「预算对齐双口径」设计 | ✅ | 与 [2606.17799](https://arxiv.org/abs/2606.17799) 呼吁一致 |
| 15 | P7 自进化可靠 | evo-* 四门立项 + 人工接受 / 自动开关 + 同主题查重 | 🟡 | 无预测-验证配对、无接受后回滚、无回归来源归因 |
| 16 | P8 成本归因 | cost-observability 域：按车道记账、token 三档预算、停滞记账 | 🟡 | 无阶段归因（Tokenomics）/ 组件归因（HarnessTax）/ 估算模型（ACEM） |
| 17 | P8 模型路由 | 按角色绑 provider；fast/full 模式启发式 | 🟡 | 无「廉价档先跑 N 轮 → 读轨迹升级」路由 |
| 18 | P9 记忆 | 知识真相源（规则级，index-first，含代码锚点体检） | 🟡 | 无经验级（验证→修复→教训）；知识页不校验「规则所述代码仍成立」（锚点存在性 ≠ 语义有效） |
| 19 | P10 可证成性 | 证据链、`admin_alerts.json`、`hook_audit.jsonl`、verdict 指纹缓存 | 🟡 | 裁决不绑 (模型, prompt 哈希, 工具定义, 配置哈希) |
| 20 | P10 版本绑定审批 | `/fenix-approve` 审 diff 后推送；迟到 verifier 结果丢弃 | 🟡 | approve 是否绑定 commit SHA、新提交是否使批准失效需核实 |
| 21 | P10 治理转换 | self-review → todo → evolution → evo-* SPEC | ✅ | 与 [2607.01087](https://arxiv.org/abs/2607.01087)「失效→治理机制」同构 |
| 22 | 并发冲突（[2610.04779](https://arxiv.org/abs/2610.04779)） | merge-back 冲突处置、repair 车道、stash 三分诊、depends_on | 🟡 | 无血缘冲突预测（47.3% 冲突发生在不相交文件集） |
| 23 | 部署后回流（two-gap） | 集成验证（真实工位）为部署前最后一环 | ❌ | 无线上证据 → 修订 spec / 场景 / 评估器的回流 |
| 24 | 执行安全沙箱 | worktree 写盘隔离；无网络 / 命令策略 | ❌ | 已在 24 条 B1（P0），本文不重复 |

**统计**：✅ 6 ｜ 🟡 13 ｜ ❌ 5。

---

## 6. fenix 已解决 / 领先的问题（可引用的学术支撑）

这一节是「对外叙事」的弹药库：每条 fenix 机制对应哪篇论文的哪个实证结论。

| fenix 机制 | 学术支撑 | 引用口径 |
|---|---|---|
| **确定性闸门 > prompt 自觉** | Growing Harness [2609.26760](https://arxiv.org/abs/2609.26760)：把控制从模型上下文搬进代码，LLM 调用 −76–92%；[2612.31933](https://arxiv.org/abs/2612.31933)：零 hook 的 prose 规则逃逸率 84–86%，硬门才行；[2611.05094](https://arxiv.org/abs/2611.05094)：编排器「自己跑自己判」是弱 点 | 「fenix 从第一版就把闸门做成零 LLM」 |
| **场景冻结防放水** | HoH [2609.01481](https://arxiv.org/abs/2609.01481)「约束可验证产物而非规定工作流」「实现时测试与独立评估分离」；Verification-Stopping Asymmetry：agent 会把签名迁移测试改写成绕过 AST 检查的间接调用 | 「同一把尺子量到底」有文献背书 |
| **产物硬门 / 证据链 / 完成度门** | Soei [2610.39468](https://arxiv.org/abs/2610.39468)：57.8% 完成标记无证据、23.4% 编辑后无独立检查 | fenix 的「任务书全勾 + 交付物在册 + 零变更守卫」直接封住这两个数字 |
| **blocked-env 不判 bug / infra 退款** | 伪失败是最大 token 浪费源（HoH、Loop Engineering 停止条件） | — |
| **预算熔断 / judge 上限 / 冷却** | HoH「repair 与 capability growth 平衡」；Loop Engineering 六要素之「停止条件」；Kitchen Loop「漂移控制自动暂停」 | — |
| **治理自愈双车道 + 告警闭环** | Governance Conversion [2607.01087](https://arxiv.org/abs/2607.01087)；SLR [2605.15245](https://arxiv.org/abs/2605.15245)：工业缓解策略收敛于「把 agent 行为限制在可验证有界空间」 | — |
| **知识真相源（规则级，只留最终态）** | Intent Debt [2603.22106](https://arxiv.org/abs/2603.22106)；MOOSEDev [2608.13662](https://arxiv.org/abs/2608.13662) 的 supersession / 完整性查询；PROJECTMEM [2606.12329](https://arxiv.org/abs/2606.12329) append-only + 投影 | fenix 的「归档=历史、真相源=现行法」与之一致 |
| **自举 600+ SPEC / 自进化外环** | HoH 多日 70+ 迭代；Kitchen Loop 285+ 迭代零回归；Meta-Engineering Harness 外环校准；RHO 无 ground-truth 自优化 | — |
| **评测协议（尺子独立、预算对齐、预注册、非劣性）** | Benchmarks Misaligned [2606.17799](https://arxiv.org/abs/2606.17799)；Evidence-Based SE [2610.35348](https://arxiv.org/abs/2610.35348)；HarnessTax 预算对齐双口径 | fenix-sdlc-evolution 已按文献纪律设计 |

---

## 7. 未解决 / 部分解决 → fenix 需求候选（R1–R14）

优先级判据沿用姊妹篇：**P0** = 不做则核心闭环的「可信」有缺口（裁决可被质疑）；**P1** = 运营与质量成熟度；**P2** = 远期形态。「形态」一列对齐 fenix「文件即状态、确定性闸门」哲学。

| # | 需求候选 | 解决的问题 | 文献依据 | 建议形态 | 与 24 条关系 | 优先级 |
|---|---|---|---|---|---|---|
| **R1** | **Oracle 强度门** | P2-6 | 80.2% 弱 oracle [2606.18168](https://arxiv.org/abs/2606.18168)；伪断言 [2612.31933](https://arxiv.org/abs/2612.31933) | 场景落盘守卫扩展：每个场景 ≥1 条「强断言」（`text_contains` / `json_path` 带 expected / `exit_code`+`output_match` 组合 / `file_content`），纯 `element_exists` / 仅 `navigate` 的场景在冻结前打回 planner；强断言占比进 `report.json` summary 与度量字典 | 新增（E1 安全车道的同构物） | **P0** |
| **R2** | **需求级溯源** | P3-4 | traceSDD TDR 86–88% [2606.30689](https://arxiv.org/abs/2606.30689)；SE 3.0 元模型 | `spec.md` 的 `### Requirement` 加稳定 REQ-ID；`test_scenarios.json` 每场景 `covers: [REQ-ID]`；planner 出题后机械对账「每个 Requirement ≥1 场景」；可选 implementer 在 PR 描述引用 REQ-ID | 新增（C1 架构 wiki 的对偶：C1 管「结构」，R2 管「意图→验证」） | **P0** |
| **R3** | **Spec↔Code 漂移门** | P3-5 | Spec Growth Engine 漂移门为合并阻塞 [2606.27045](https://arxiv.org/abs/2606.27045)；EA-Graph 证据失效 [2608.04278](https://arxiv.org/abs/2608.04278) | 两段：①merge-back 前检查 `spec/changes/<spec>/` 与分支代码是否「声明了却未实现」（声明类 lint 已有，扩到 Requirement 级）；②归档后周期任务：对 `#### Scenario` 跑一次冻结场景（复用回归闸门车道），场景失效 → `spec_stale` 信号 | 新增；与 C1「符号索引校验锚点存活」协同 | **P1** |
| **R4** | **Spec 质量评分** | P1-2 | EPIC 40 实践 / 10 维度 [2610.07534](https://arxiv.org/abs/2610.07534)；SDAD Ambiguity Tax [2608.20341](https://arxiv.org/abs/2608.20341) | spec-review 增「质量维度」输出（可判项机械化：每个 Requirement 有 Scenario、SHALL/MUST 用法、无「应该」、边界条件声明、非目标段存在；不可判项 LLM 打分），分数进 `.spec.yaml` 与 Dashboard | 新增 | **P1** |
| **R5** | **可维护性一等门禁** | P4-11 | Volume-Quality 倒律 [2605.02741](https://arxiv.org/abs/2605.02741)；22.7% 存活 [2603.28592](https://arxiv.org/abs/2603.28592)；13.3% 过功能违结构 [2603.27745](https://arxiv.org/abs/2603.27745) | ①收工守卫加静态门：diff 级圈复杂度增量 / 函数长度 / 新增文件体积阈值（可配置，缺省只告警）；②台账准入复核：maintainability 的 critical 入账；③code-fix 修复结果用 CarryBench 式「下游任务难度」抽检 | 新增 | **P1** |
| **R6** | **安全宪法层 + 扫描车道** | P5-12 | Constitutional SDD −73% [2602.02584](https://arxiv.org/abs/2602.02584)；漏洞传播 35.4% [2611.11455](https://arxiv.org/abs/2611.11455) | `.fenix/constitution.yaml`（版本化、CWE 派生约束）注入 planner-plan / implementer / spec-review；零 LLM 扫描器（bandit / semgrep / npm audit）输出进 code-fix 车道作激活源 | **扩展 E1**：E1 是扫描车道，R6 加「写入 spec 层」 | **P1** |
| **R7** | **Harness 纵向回归套件** | P6-13 | Don't Blame the LLM 35 版受控 [2607.03691](https://arxiv.org/abs/2607.03691)；HarnessTax 组件成本 [2612.05657](https://arxiv.org/abs/2612.05657) | fenix-sdlc-evolution 冻结 Path 2 的 30 格 ruler，每个 fenix release（或 agents_v2 类 prompt 改动）重跑 baseline 臂 → 产出「版本 × 保持率 / cost_per_pass」曲线；超噪声底线自动告警 | 本仓库 P2 之后的自然延伸 | **P0** |
| **R8** | **行为元组溯源** | P10-19 | 47 平台 0 家输出内容寻址身份 [2608.23610](https://arxiv.org/abs/2608.23610)；仅 15/325 实验报 harness 版本 [2610.35348](https://arxiv.org/abs/2610.35348) | STATE.md 每 SPEC 增 `provenance:` 块：model_id、agents/ 目录内容哈希、config_sha256、harness_commit、provider 路由；`report.json` 与 `admin_alerts` 同步携带；Dashboard 详情页展示 | 新增（B4 审计日志的人因面互补：R8 是机器面） | **P0** |
| **R9** | **经验级记忆（验证→修复→教训）** | P9-18 | S-Code +10–12pp [2612.07455](https://arxiv.org/abs/2612.07455)；MemDev-Bench 警告「不重估适用性」[2610.27524](https://arxiv.org/abs/2610.27524)；MemTrace 恢复前校验 [2610.04838](https://arxiv.org/abs/2610.04838) | bug-found → fix 通过后，judge 产出一行「教训」（失败签名 + 根因 + 修复模式 + 锚定的文件/符号 + 内容哈希）投 `_inbox/`（走现有折叠管线，不另建记忆系统）；implementer 派发前按文件路径 precheck（PROJECTMEM 式 Memory-as-Governance），命中则附上下文并要求显式重估适用性；哈希过期即标 unprovable | 修订 G3 的「不做隐式记忆」：经复核进真相源 = 仍是显式记忆 | **P1** |
| **R10** | **轨迹条件路由** | P8-17 | SWE-Router Bayes 最优 [2607.00053](https://arxiv.org/abs/2607.00053)；Triage 代码健康度 [2604.07494](https://arxiv.org/abs/2604.07494) | fast-track 允许绑廉价档；N 轮后读部分轨迹（是否已定位、编辑区域数、测试信号）决定续跑或升 full + 换档；路由决策进 STATE 供回测 | 新增 | **P2** |
| **R11** | **自进化安全三件套** | P7-15 | AHE 决策可观测 [2604.25850](https://arxiv.org/abs/2604.25850)；PRECEPT keep-if-improves [2611.33519](https://arxiv.org/abs/2611.33519)；Origin Attribution [2610.17488](https://arxiv.org/abs/2610.17488)；EvoMal [2608.25776](https://arxiv.org/abs/2608.25776) | ①每个 evo-* SPEC 草稿必含 `prediction:`（预期改善的度量与幅度），归档后下一评测轮机械回填 `verified:`；②「允许框架自改进」自动接受加条件：预测可度量 + R7 套件非劣；③回归（R7 告警 / regression 闸门失败）自动回溯到最近 N 个 evo 归档并列嫌疑（git 血缘 + 失败签名） | 新增 | **P1** |
| **R12** | **结构化需求澄清** | P1-1 | ReqElicitGym <50% 隐式需求 [2602.18306](https://arxiv.org/abs/2602.18306)；OntoAgent 本体引导 +33% [2605.05828](https://arxiv.org/abs/2605.05828) | `/fenix-new` 澄清段按「项目类型 × 交付形态」查表提问清单（web：空态/错误态/权限/并发/移动端；api：鉴权/幂等/分页/错误码；cli：退出码/落盘/幂等）；用户可跳过但 SPEC 记录「未澄清项」 | 新增；清单可由 R4 的质量维度反推 | **P2** |
| **R13** | **血缘冲突预测** | 并发冲突 [2610.04779](https://arxiv.org/abs/2610.04779) | 47.3% 冲突来自不相交文件集；lineage-union 规则 AUROC 0.877 | 派发前对在飞 SPEC 的 Deliverables 路径集做 `git merge-tree` 预演（0.02s 级），冲突风险高的 SPEC 延后或合并派发 | 新增 | **P2** |
| **R14** | **部署后证据回流** | two-gap [2609.12039](https://arxiv.org/abs/2609.12039) | Kitchen Loop「As a User ×1000」 | 依赖 A3/E2：线上告警 / CI 失败 → 自动立项，SPEC 模板带「修订哪一层（spec / 场景 / 评估器）」字段 | 24 条 E2 的方法论补强 | **P2** |

**建议立项顺序**：第一批 **R8 → R1 → R7**（都是「把已有机制补上溯源/门/尺」，改动面小、审计价值高）；第二批 **R2 + R4**（spec 层质量，相辅相成）→ **R11**（让 evo 闭环可测）→ **R5 + R6**（质量纵深）；第三批 R3 / R9 / R12 / R10 / R13 / R14。

---

## 8. 可应用到 fenix 改进的研究方法

### 8.A 实验设计方法（服务 fenix-sdlc-evolution P2 及以后）

| 方法 | 出处 | 怎么用到 fenix |
|---|---|---|
| **析因消融 + 故障注入** | SE 3.0 协议 [2612.25996](https://arxiv.org/abs/2612.25996) | 协议现有 6 臂是「拆机制」；加一臂**故障注入**：在患者树植入已知缺陷（按缺陷分类：边界 / 空值 / 并发 / 安全），测各门的**检出率**——这直接填度量字典里空着的「契约违例检出率 / 评审门精度」两项 |
| **差分中的差分（方阵设计）** | [2612.00693](https://arxiv.org/abs/2612.00693) | fenix 的「harness 中立」是稀缺实验条件：Claude Code 通道 × DSH 通道 × 2 模型 = 2×2 方阵，同协议跑 Path 2 的 10 格，回答「fenix 的机制增益是否模型特定」 |
| **重复运行噪声底线** | [2612.47484](https://arxiv.org/abs/2612.47484)：区分 3 点需 12–15 次 | 协议 §5.3 的 3 次重复只能「定噪声」不能「测小效应」；建议：二元 verdict 只作粗判，**场景级保持率**（连续量）作主指标；在报告里明示「n=30 × 3 次的分辨率下限」 |
| **纵向受控（固定模型变 harness）** | [2607.03691](https://arxiv.org/abs/2607.03691) | 即 R7：每 release 跑冻结 ruler；把「agents/*.md 的 sha」当自变量，可把回归归因到具体 prompt 改动 |
| **预算对齐双口径 + 组件级成本** | HarnessTax [2612.05657](https://arxiv.org/abs/2612.05657) | 协议已有 `pass_rate_at_equal_token` / `cost_per_pass`；加**组件成本拆分**：每车道每次调用的 system prompt token / 工具定义 token / 累积上下文 token 三列，找「重复发送税」 |
| **预注册 + 配对 bootstrap + 非劣性** | 协议 v2.1 已有 | 保持；补一条**预注册的阴性结果登记**（如 [2609.04218](https://arxiv.org/abs/2609.04218) 撤回未复现结论的做法） |
| **挖掘自有档案** | SpecMine [2608.25202](https://arxiv.org/abs/2608.25202) · AgentTorrent [2611.15436](https://arxiv.org/abs/2611.15436) · Debt behind boom [2603.28592](https://arxiv.org/abs/2603.28592) | 629 个归档零新实验成本可回答：spec 修订率与首修时点（对标 92% / 半天）；冻结场景的 oracle 强度分布（对标 80.2% 弱）；code-fix 修复后 30 天存活率（对标 22.7%）；Docs Impact 声明与实际文档改动的符合率 |
| **多声部证据账本** | [2608.13867](https://arxiv.org/abs/2608.13867) | 把 `admin_alerts.json` 的信号 → 处置 → 结果做成「可靠性记录」目录（193 条 gated practices 的形态），供 administrator agent index-first 消费 |

### 8.B 度量方法（扩 `metrics-dictionary.md`）

| 度量 | 出处 | 口径迁移到 fenix |
|---|---|---|
| Oracle 八分类占比 | [2606.18168](https://arxiv.org/abs/2606.18168) | 对 `test_scenarios.json` 的断言做句法分类；新增 `oracle_strength_dist` 字段；R1 落地后作为门的命中率 |
| 自动幻觉检测率 TDR | traceSDD [2606.30689](https://arxiv.org/abs/2606.30689) | R2 落地后：代码中引用的 REQ-ID 是否真存在于 spec；实现未引用任何 REQ 的场景比例 |
| EPIC 质量分 | [2610.07534](https://arxiv.org/abs/2610.07534) | spec-review 输出维度分；与 `first_pass_rate` 做相关，验证「spec 质量前 1/3 → bug-fix 更少」在 fenix 负载上成立否 |
| Spec 修订率 / 首修时点 | [2612.42209](https://arxiv.org/abs/2612.42209) | git log `spec/changes/<spec>/*.md` 的提交数与首修间隔 |
| 阶段 token 归因 | Tokenomics [2601.14470](https://arxiv.org/abs/2601.14470) | 车道 → 阶段映射（planner=Design、implementer=Coding、verifier=Testing、code-review+judge=Review、knowledge-distill=Documentation）；对标「Review 占 59.4%」 |
| ACEM 三因子 | [2608.02582](https://arxiv.org/abs/2608.02582) | Revision Factor = `_impl_run_budget_used`；Context Factor = `_cache_read_tokens / _tokens_in`；HITL Intensity = 告警升级次数 × 人工处置时长（需 B4 审计流） |
| Harness 可靠性指标 | Soei [2610.39468](https://arxiv.org/abs/2610.39468) | fenix 已把「无证据完成」做成硬门，改为统计**门命中率**：任务书完成度门 / 交付物门 / 零变更门各拦下多少 run——这是文献只能「观测」而 fenix 可以「阻断并计数」的地方 |
| 多维护者可维护性 | CarryBench [2612.45894](https://arxiv.org/abs/2612.45894) | code-fix 批次抽样：冻结产物 → 固定 maintainer profile（observer / consumer / tester）跑下游任务，测通过率与步数 |
| 结构 oracle | NITR [2603.27745](https://arxiv.org/abs/2603.27745) | 依赖控制 / 职责分解探针，作 R5 静态门的校准集 |
| 方差预算 | [2612.47484](https://arxiv.org/abs/2612.47484) | 生产态：同 SPEC 多 attempt 的 verdict 一致率（STATE 已有 attempt 历史），flaky 率按项目类型分层 |

### 8.C 机制设计方法（可直接转 SPEC 的「做法」）

| 做法 | 出处 | 落到 fenix 哪里 |
|---|---|---|
| **决策可观测**：每次编辑附自声明预测，下轮验证 | AHE [2604.25850](https://arxiv.org/abs/2604.25850) | R11-①：evolution agent 的 SPEC 草稿增 `prediction` 必填段 |
| **Keep-if-improves 门**：修订仅当新执行显示改善且功能不退 | PRECEPT [2611.33519](https://arxiv.org/abs/2611.33519) | R11-②：自动接受的开关加条件 |
| **验证修复 → 经验，审批后发布，两名独立评估者** | S-Code [2612.07455](https://arxiv.org/abs/2612.07455) | R9：judge 产教训 → `_inbox` → 蒸馏折叠（现有两道人/机复核即「审批」） |
| **不可证则不猜**：声明锚定产物内容哈希，替换内容缺失即 unprovable | EA-Graph [2608.04278](https://arxiv.org/abs/2608.04278) · MemTrace [2610.04838](https://arxiv.org/abs/2610.04838) | R9 的教训锚点 + 知识页代码锚点体检升级：存在性 → 内容哈希匹配 |
| **编辑前文件级 precheck** | PROJECTMEM [2606.12329](https://arxiv.org/abs/2606.12329) | R9：implementer 派发 prompt 注入「该文件历史失败/修复」摘要 |
| **宪法入 spec 层** | Constitutional SDD [2602.02584](https://arxiv.org/abs/2602.02584) | R6：`.fenix/constitution.yaml` + spec 模板「安全约束」段 |
| **漂移门 = 合并阻塞** | Spec Growth Engine [2606.27045](https://arxiv.org/abs/2606.27045) | R3：merge-back 前置检查扩到 Requirement 级 |
| **版本绑定审批、fail-closed** | Loop Engineering [2611.18571](https://arxiv.org/abs/2611.18571) | 核实 `/fenix-approve` 是否绑 commit SHA；若否，新提交后批准失效需重审 |
| **先跑廉价档再读轨迹升级** | SWE-Router [2607.00053](https://arxiv.org/abs/2607.00053) | R10 |
| **执行即交付契约** | Execution-Verified [2612.13330](https://arxiv.org/abs/2612.13330) | fenix 已有（验证不过不进 done）；可借其「typed repair + 最小可验证骨架兜底」思路强化 fastlane 的回落路径 |
| **把重复控制搬进代码** | Growing Harness [2609.26760](https://arxiv.org/abs/2609.26760) | 持续原则：agents/*.md 中反复出现的程序性规则（如 evolution.md 的并入脚本）应下沉为 `bin/` 脚本，prompt 只留语义判断 |

### 8.D 三个具体实验提案（可直接排进 P2）

**E1「Oracle 门是否改变产出」**（R1 落地后）
- 臂：baseline vs. +oracle 门；Path 2 的 web+api 子集（≈20 格）；主指标：冻结 pass 集保持率（非劣性，N=5）；辅指标：强断言占比、planner 重出题次数、tokens。
- 预注册预测：保持率非劣；强断言占比 +20pp 以上；planner token +≤15%。

**E2「知识真相源是否被消费且有效」**（回答度量字典的 `knowledge_page_hit`）
- 臂：baseline vs. wo_distill（已有臂）vs. `knowledge_n=0`（已有分层）；主指标：`first_pass_rate` 差 + `rounds`；机制指标：implementer run 日志中 index-first 读取的知识页是否出现在其产出（grep 能力页「代码锚点」路径）。
- 这是文献 [2610.27524](https://arxiv.org/abs/2610.27524) 的警示「记忆也会引入失败」在 fenix 上的直接检验：看 wo_distill 是否反而更高。

**E3「过程 vs 能力」**（复现 [2609.04218](https://arxiv.org/abs/2609.04218) 的 process-over-capability 测试）
- 2×3：{baseline, wo_verify_engine, wo_attribution} × {强模型, 中模型}；主指标保持率。
- 若模型档效应 > 机制效应（文献在严格评分下的结论），则 fenix 的叙事应调整为「让弱模型达到强模型的可靠性」而非「提升绝对成功率」——这恰是 [2609.26760](https://arxiv.org/abs/2609.26760) 与 HERMES [2610.07832](https://arxiv.org/abs/2610.07832) 证明可行的方向。

---

## 9. 与既有产业对标（24 条）的关系

| 本文需求 | 对应 24 条 | 关系 |
|---|---|---|
| R1 Oracle 门 | E1 安全车道 | 同构：都是「零 LLM 检查器 → 修复车道激活源」 |
| R2 需求级溯源 | C1 架构 wiki | 对偶：C1 管「结构事实」，R2 管「意图→验证链」 |
| R3 漂移门 | C1（锚点存活校验） | 协同：C1 符号索引可机械化 R3 的 Requirement 级对账 |
| R4 Spec 质量评分 | C2 Agent Readiness | 同构：C2 是项目级体检，R4 是 SPEC 级体检 |
| R5 可维护性门禁 | — | **新增**（产业对标未覆盖） |
| R6 安全宪法层 | E1 | 扩展：E1 是事后扫描，R6 加「写入 spec 层」 |
| R7 纵向回归套件 | — | **新增**（产业对标未覆盖；本仓库自然延伸） |
| R8 行为元组溯源 | B4 审计日志 | 互补：B4 是人因事件流，R8 是机器行为元组 |
| R9 经验级记忆 | G3 Agent 记忆 | **修订**：G3 说「不做隐式记忆」，R9 的教训经 `_inbox` 复核折叠，仍是显式记忆 |
| R10 轨迹路由 | — | **新增** |
| R11 自进化安全 | — | **新增**（产业对标未覆盖） |
| R12 结构化澄清 | G2 Playbook 模板 | 协同：提问清单可入模板库 |
| R13 血缘冲突预测 | — | **新增** |
| R14 部署后回流 | E2 事故通道 | 方法论补强 |

产业对标四条差距边（触发集成 / 执行安全 / 生态 / 代码库理解）本文**完全未触及**——它们是产品形态问题，学术文献几乎不讨论；本文六条 gap 方向（Oracle / 溯源漂移 / 可维护安全 / harness 测量 / 行为元组 / 经验进化）则是产业对标**结构上看不到**的，因为对标物是一线产品的公开文档，不披露这些机制。两份报告合起来才是完整的需求面。

---

## 10. 建议的下一步

1. **本周可做**：R8 行为元组溯源——在 `core/state_machine.py` 写 STATE 时加 `provenance` 块（agents 目录哈希用 `git hash-object` 聚合，config 用 sha256），`verify_report.py` 同步携带；一个 fast-track SPEC 的体量。
2. **下一个 P1 批次**：R1 Oracle 门（扩 `core/hook_engine.py` 的场景落盘守卫 + `core/verify_scenarios.py` 的断言分类）→ R7 纵向套件（本仓库加 `run_release_regression.py`，复用 `run_batch.py` 与 `batches/p1_baseline.json`）。
3. **需要裁决的取舍**：R5 要复核「台账准入默认仅缺陷」这一设计——文献证据（体量-质量倒律、22.7% 存活）指向 maintainability 至少 critical 档应入账；建议先用 §8.A「挖掘自有档案」跑一次 code-fix 修复存活率，拿 fenix 自己的数字再决定。
4. **投递真相源**：本文 §0 的六条 gap 与 §7 的 R1–R14 可压缩为一篇 `_inbox` 候选条目（`spec/knowledge/_inbox/arxiv-ai-native-sdlc-literature-gap-2026-12.md`），与既有 `benchmark-baseline` 能力页（产业对标）并列，供 evolution agent 立项查重时同时看到两份对标。

---

## 附录 A：精读论文清单（按主题簇）

> arXiv ID 已做成链接，可直接点击。检索：arXiv API 10 组查询，去重 228 篇，按相关度精读摘要约 120 篇；下表按主题簇去重收录。

### 范式与综述（15 篇）

| 日期 | arXiv | 标题 |
|---|---|---|
| 2026-12-16 | [2612.25996](https://arxiv.org/abs/2612.25996) | Software Engineering 3.0: A Specification-Driven Agentic Engineering Paradigm |
| 2026-10-03 | [2611.23260](https://arxiv.org/abs/2611.23260) | Software Engineering for LLM-Based Agents: A Lifecycle-Oriented Survey |
| 2026-06-27 | [2606.28791](https://arxiv.org/abs/2606.28791) | From Determinism to Delegation: AI-Native Software Engineering and the Evolution of the Agentic Engineer |
| 2026-06-11 | [2606.12986](https://arxiv.org/abs/2606.12986) | The Rise of AI-Native Software Engineering: Implications for Practice, Education, and the Future Workforce |
| 2026-06-03 | [2606.04967](https://arxiv.org/abs/2606.04967) | From Prompt to Process: a Process Taxonomy and Comparative Assessment of Frameworks Supporting AI Software Development Agents |
| 2026-05-18 | [2605.18747](https://arxiv.org/abs/2605.18747) | Code as Agent Harness |
| 2026-05-14 | [2605.15245](https://arxiv.org/abs/2605.15245) | Assistance to Autonomy: A Systematic Literature Review of Agentic AI across the Software Development Life Cycle |
| 2026-05-05 | [2608.20341](https://arxiv.org/abs/2608.20341) | SDAD: Spec-Driven Agentic Development for the AI-Native SDLC |
| 2026-04-16 | [2604.15468](https://arxiv.org/abs/2604.15468) | The Semi-Executable Stack: Agentic Software Engineering and the Expanding Scope of SE |
| 2026-03-26 | [2603.25723](https://arxiv.org/abs/2603.25723) | Natural-Language Agent Harnesses |
| 2026-01-14 | [2601.09822](https://arxiv.org/abs/2601.09822) | LLM-Based Agentic Systems for Software Engineering: Challenges and Opportunities |
| 2025-10-22 | [2510.19692](https://arxiv.org/abs/2510.19692) | Toward Agentic Software Engineering Beyond Code: Framing Vision, Values, and Vocabulary |
| 2025-09-07 | [2509.06216](https://arxiv.org/abs/2509.06216) | Agentic Software Engineering: Foundational Pillars and a Research Roadmap |
| 2024-10-08 | [2410.06107](https://arxiv.org/abs/2410.06107) | Towards AI-Native Software Engineering (SE 3.0): A Vision and a Challenge Roadmap |
| 2024-08-06 | [2408.03416](https://arxiv.org/abs/2408.03416) | The AI-Native Software Development Lifecycle: A Theoretical and Practical New Methodology |

### Harness 工程（24 篇）

| 日期 | arXiv | 标题 |
|---|---|---|
| 2026-12-27 | [2612.47484](https://arxiv.org/abs/2612.47484) | Same Agent, Same Task, Different Outcome: What Can a Harness Recover from Coding-Agent Run-to-Run Variance? |
| 2026-12-03 | [2612.05657](https://arxiv.org/abs/2612.05657) | HarnessTax: How Much Does the Harness Matter for Coding Agents? |
| 2026-12-01 | [2612.00693](https://arxiv.org/abs/2612.00693) | Can Coding-Agent Leaderboards Tell Whether a Harness Advantage Is Model-Specific? An Audit of Terminal-Bench and SWE-bench |
| 2026-11-30 | [2611.40368](https://arxiv.org/abs/2611.40368) | Everything Is a Commit: git-harness, a Git-Native Coding Agent Harness |
| 2026-11-11 | [2611.15436](https://arxiv.org/abs/2611.15436) | AgentTorrent: A Dataset of Context and Harness Engineering Artifacts on GitHub |
| 2026-10-26 | [2610.35348](https://arxiv.org/abs/2610.35348) | Toward Evidence-Based Agentic Software Engineering |
| 2026-10-20 | [2610.28380](https://arxiv.org/abs/2610.28380) | Object-Oriented Harness: Evolving Agent Harnesses through Object-Oriented Design |
| 2026-10-06 | [2610.07832](https://arxiv.org/abs/2610.07832) | Harness Engineering for Software Engineering via Modular Executable Dev-Primitives |
| 2026-09-26 | [2609.32459](https://arxiv.org/abs/2609.32459) | Beyond the Model: Demystifying Harness Effects in Software Engineering Agents |
| 2026-09-25 | [2609.32014](https://arxiv.org/abs/2609.32014) | Methodological Harness in Agentic Software Engineering: An Empirical Study on Mining Software Repositories |
| 2026-09-22 | [2609.26760](https://arxiv.org/abs/2609.26760) | Grow the Harness, Not the Context: From Strategy-Free Scaffolds to Reusable Specialist Agents |
| 2026-09-13 | [2611.05391](https://arxiv.org/abs/2611.05391) | Agent Harness Awareness: Turning Verified Telemetry into Operational Control for Tool-Using Agents |
| 2026-09-04 | [2609.05736](https://arxiv.org/abs/2609.05736) | Beyond Prompts: Measuring and Optimizing LLM Tool-Agent Harnesses |
| 2026-09-01 | [2609.01481](https://arxiv.org/abs/2609.01481) | Harness-of-Harness: Multi-Day Autonomous Software Development with Continual Improvement |
| 2026-08-26 | [2608.26218](https://arxiv.org/abs/2608.26218) | Same Model, Different Harness: Different Coding-Agent Results |
| 2026-08-14 | [2608.13867](https://arxiv.org/abs/2608.13867) | Engineering Reliable Coding Agents: Evaluating and Operating the System Around the Model |
| 2026-07-31 | [2608.00267](https://arxiv.org/abs/2608.00267) | LoopsBench: From Harness Engineering to Loop Engineering in Coding Agent Evaluation |
| 2026-07-24 | [2611.18571](https://arxiv.org/abs/2611.18571) | Loop Engineering: Version-Bound, Evidence-Gated Coordination for Production Coding Agents |
| 2026-07-14 | [2607.13285](https://arxiv.org/abs/2607.13285) | Harness Handbook: Making Evolving Agent Harnesses Readable,Navigable, and Editable |
| 2026-07-04 | [2607.03691](https://arxiv.org/abs/2607.03691) | Don't Blame the Large Language Model: How Agent Harness Evolution Shapes Coding Agent Quality |
| 2026-06-16 | [2606.17799](https://arxiv.org/abs/2606.17799) | Position: Coding Benchmarks Are Misaligned with Agentic Software Engineering |
| 2026-06-08 | [2606.10106](https://arxiv.org/abs/2606.10106) | What makes a harness a harness: necessary and sufficient conditions for an agent harness |
| 2026-05-25 | [2605.25665](https://arxiv.org/abs/2605.25665) | Meta-Engineering Harnesses for AI-Native Software Production: A Contract-Driven Adversarial Verification Architecture with Early Deployment Report |
| 2026-04-28 | [2604.25850](https://arxiv.org/abs/2604.25850) | Agentic Harness Engineering: Observability-Driven Automatic Evolution of Coding-Agent Harnesses |

### Spec-Driven（16 篇）

| 日期 | arXiv | 标题 |
|---|---|---|
| 2026-12-25 | [2612.42209](https://arxiv.org/abs/2612.42209) | How Often and How Early Are Specifications Revised in Spec-Driven Development? |
| 2026-11-11 | [2611.15920](https://arxiv.org/abs/2611.15920) | Spec-Driven PBT: Deriving Semantic Invariants from Code Specifications for Agentic Property-based Testing |
| 2026-11-03 | [2611.05094](https://arxiv.org/abs/2611.05094) | A Gated Spec-Driven Workflow: An Audit-Trail Study of Coding-Agent Work |
| 2026-10-06 | [2610.07534](https://arxiv.org/abs/2610.07534) | The EPIC Framework for Spec-Driven Development |
| 2026-09-21 | [2609.24348](https://arxiv.org/abs/2609.24348) | A Lean and Spec-Driven AI-Assisted Software Development Lifecycle for Applied AI Education: The AI-SDLC Approach |
| 2026-08-31 | [2609.00252](https://arxiv.org/abs/2609.00252) | Spec-Driven Development for Agentic Software Engineering: Harnessing Human-Agent Teamwork |
| 2026-08-31 | [2608.30572](https://arxiv.org/abs/2608.30572) | Practical Implementation Report on Introducing Spec-Driven Development Using AI Agents in Software Development PBL |
| 2026-08-25 | [2608.25202](https://arxiv.org/abs/2608.25202) | Spec-Driven Development as Prescribed and as Practiced |
| 2026-08-17 | [2608.17177](https://arxiv.org/abs/2608.17177) | Grounding AI Agents in Contracts: An Empirical Evaluation of Spec-Driven Test Generation |
| 2026-06-28 | [2606.30689](https://arxiv.org/abs/2606.30689) | Citation Discipline in Spec-Driven Development: A Cross-Model Empirical Study of Output Determinism and Automated Hallucination Detection in LLM-Generated Code |
| 2026-06-25 | [2606.27045](https://arxiv.org/abs/2606.27045) | The Spec Growth Engine: Spec-Anchored, Code-Coupled, Drift-Enforced Architecture for AI-Assisted Software Development |
| 2026-05-04 | [2605.02455](https://arxiv.org/abs/2605.02455) | LLM-Assisted Repository-Level Generation with Structured Spec-Driven Engineering |
| 2026-04-07 | [2604.05278](https://arxiv.org/abs/2604.05278) | Spec Kit Agents: Context-Grounded Agentic Workflows |
| 2026-03-26 | [2603.25697](https://arxiv.org/abs/2603.25697) | The Kitchen Loop: User-Spec-Driven Development for a Self-Evolving Codebase |
| 2026-03-23 | [2603.22106](https://arxiv.org/abs/2603.22106) | From Technical Debt to Cognitive and Intent Debt: Rethinking Software Health in the Age of AI |
| 2026-01-31 | [2602.02584](https://arxiv.org/abs/2602.02584) | Constitutional Spec-Driven Development: Enforcing Security by Construction in AI-Assisted Code Generation |

### 验证与 Oracle（9 篇）

| 日期 | arXiv | 标题 |
|---|---|---|
| 2026-12-19 | [2612.31933](https://arxiv.org/abs/2612.31933) | The Verification-Stopping Asymmetry in Long-Horizon Coding Agents: A Longitudinal Single-Practitioner Multi-Agent Field Study and Controlled Multi-Repository Agent Ablation |
| 2026-12-08 | [2612.13330](https://arxiv.org/abs/2612.13330) | Execution-Verified Multiagent Pipelines for Natural Language Visualization Code Generation |
| 2026-11-01 | [2611.02285](https://arxiv.org/abs/2611.02285) | Modern Software Engineering with Verification Agents: A Spec-First Architecture for Autonomous Synthesis, Verification IRs, and Organizational Scale |
| 2026-10-29 | [2610.39468](https://arxiv.org/abs/2610.39468) | Soei: Structured Observability of Evidence and Intent for Multi-Agent AI Software Engineering |
| 2026-10-11 | [2610.15964](https://arxiv.org/abs/2610.15964) | Small but Mighty: Test Suites as Improvement Signals for Self-Evolving Agents |
| 2026-09-10 | [2609.12039](https://arxiv.org/abs/2609.12039) | Reality Is the Final Verifier: On Two Key Gaps in Agentic Software Engineering |
| 2026-07-01 | [2609.04218](https://arxiv.org/abs/2609.04218) | A Governance Methodology Layer for AI-Assisted Software Development: Defect Taxonomy, Controlled Ablation, and a Test of Process-Over-Capability |
| 2026-06-16 | [2606.18168](https://arxiv.org/abs/2606.18168) | All Smoke, No Alarm: Oracle Signals in Agent-Authored Test Code |
| 2026-04-23 | [2604.21598](https://arxiv.org/abs/2604.21598) | You Don't Need Public Tests to Generate Correct Code |

### 自进化（14 篇）

| 日期 | arXiv | 标题 |
|---|---|---|
| 2026-12-04 | [2612.07455](https://arxiv.org/abs/2612.07455) | Verified Experience and Shared Skills for Safe, Speedy, Self-Evolving Coding Agents |
| 2026-11-24 | [2611.33519](https://arxiv.org/abs/2611.33519) | PRECEPT: Security Self-Improvement of Coding Agents via Evolving Principles |
| 2026-11-02 | [2611.03868](https://arxiv.org/abs/2611.03868) | EvoGroup: A Self-Evolving Harness for Group Agents in Shared Contexts |
| 2026-10-12 | [2610.17488](https://arxiv.org/abs/2610.17488) | Origin Attribution for Unsafe Behavior in Self-Evolving Multi-Agent Coding Systems |
| 2026-09-30 | [2610.00650](https://arxiv.org/abs/2610.00650) | Self-Evolving Coding Rules for AI Coding Agents |
| 2026-09-25 | [2609.35855](https://arxiv.org/abs/2609.35855) | Mara Chain: Rethinking Failure as a Stepping Stone for AI System Auto-Evolution |
| 2026-08-26 | [2608.25776](https://arxiv.org/abs/2608.25776) | EVOMAL: Self-Poisoning in Self-Evolving Coding Agents |
| 2026-08-07 | [2608.07645](https://arxiv.org/abs/2608.07645) | Mendel Gödel Machine: Recursive Self-Improving Coding Agents via Comparative Evolution |
| 2026-08-04 | [2608.03392](https://arxiv.org/abs/2608.03392) | Self-Evolving Coding Agents |
| 2026-06-04 | [2606.05922](https://arxiv.org/abs/2606.05922) | Evolving Agents in the Dark: Retrospective Harness Optimization via Self-Preference |
| 2026-04-29 | [2604.27264](https://arxiv.org/abs/2604.27264) | Self-Evolving Software Agents |
| 2026-03-26 | [2603.25111](https://arxiv.org/abs/2603.25111) | SEVerA: Verified Synthesis of Self-Evolving Agents |
| 2025-11-17 | [2511.13646](https://arxiv.org/abs/2511.13646) | Live-SWE-agent: Can Software Engineering Agents Self-Evolve on the Fly? |
| 2025-10-24 | [2510.21614](https://arxiv.org/abs/2510.21614) | Huxley-Gödel Machine: Human-Level Coding Agent Development by an Approximation of the Optimal Self-Improving Machine |

### 技术债与可维护性（10 篇）

| 日期 | arXiv | 标题 |
|---|---|---|
| 2026-12-29 | [2612.45894](https://arxiv.org/abs/2612.45894) | Rethinking Maintainability Evaluation for Agent-Generated Code: A Multi-Role, Multi-Maintainer Framework |
| 2026-12-14 | [2612.23351](https://arxiv.org/abs/2612.23351) | Same Issues, Different Fixes: Code Quality in LLM-Generated and Human-Written Patches |
| 2026-12-01 | [2612.00752](https://arxiv.org/abs/2612.00752) | Complexity as Change Cost: A Unified Software Complexity Model and the Solvability Boundary of AI Coding Agents |
| 2026-11-11 | [2611.15310](https://arxiv.org/abs/2611.15310) | Technical Debt Risks in AI-Assisted Software Development: Insights from Practitioners |
| 2026-10-13 | [2610.19167](https://arxiv.org/abs/2610.19167) | Beyond Functional Correctness: Static Code Quality Profiling of LLM-Generated Code |
| 2026-06-06 | [2609.04208](https://arxiv.org/abs/2609.04208) | AI Writes Code, Humans Pay the Debt. An Empirical Study on the Sustainability and Evolution of Agent-Generated Code |
| 2026-05-04 | [2605.02741](https://arxiv.org/abs/2605.02741) | AI-Generated Smells: An Analysis of Code and Architecture in LLM and Agent-Driven Development |
| 2026-03-30 | [2603.28592](https://arxiv.org/abs/2603.28592) | Debt Behind the AI Boom: A Large-Scale Empirical Study of AI-Generated Code in the Wild |
| 2026-03-29 | [2603.27745](https://arxiv.org/abs/2603.27745) | Needle in the Repo: A Benchmark for Maintainability in AI-Generated Repository Edits |
| 2026-01-12 | [2601.07786](https://arxiv.org/abs/2601.07786) | "TODO: Fix the Mess Gemini Created": Towards Understanding GenAI-Induced Self-Admitted Technical Debt |

### 记忆与上下文（11 篇）

| 日期 | arXiv | 标题 |
|---|---|---|
| 2026-11-12 | [2611.17316](https://arxiv.org/abs/2611.17316) | CoReMem: Cost-Internalizing Memory for Successive Coding Tasks with Prospective Valuation |
| 2026-10-26 | [2610.36153](https://arxiv.org/abs/2610.36153) | Stratum: Repository Memory for Coding Agents Beyond the Context Window |
| 2026-10-20 | [2610.27524](https://arxiv.org/abs/2610.27524) | MemDev-Bench: Does Memory Help Code Agents?Benchmarking Memory Systems over Real Repository Histories |
| 2026-10-08 | [2610.11578](https://arxiv.org/abs/2610.11578) | Chronos Enables Code Agents to Reason over Software Evolution |
| 2026-10-04 | [2610.04838](https://arxiv.org/abs/2610.04838) | MemTrace: State-Consistent Memory for Long-Horizon Coding Agents |
| 2026-10-03 | [2610.04779](https://arxiv.org/abs/2610.04779) | Asymmetric Repository Lineage Modeling and Verifier-Guided Coordination in Concurrent AI Coding Agents |
| 2026-09-10 | [2609.11728](https://arxiv.org/abs/2609.11728) | Reproducibility in the Age of Agentic AI: Context Engineering at the Timescale of a Codebase |
| 2026-08-31 | [2609.05510](https://arxiv.org/abs/2609.05510) | Memory as Infrastructure: Reliability Engineering for Persistent Agent Memory in Months-Long LLM-Assisted Development |
| 2026-08-13 | [2608.13662](https://arxiv.org/abs/2608.13662) | Ontology-Grounded Project Memory for Coding Agents |
| 2026-08-04 | [2608.04278](https://arxiv.org/abs/2608.04278) | EA-Graph: Artifact-Anchored Verification Memory for Coding Agents under Upstream Drift |
| 2026-06-10 | [2606.12329](https://arxiv.org/abs/2606.12329) | PROJECTMEM: A Local-First, Event-Sourced Memory and Judgment Layer for AI Coding Agents |

### 需求工程（7 篇）

| 日期 | arXiv | 标题 |
|---|---|---|
| 2026-11-10 | [2611.13925](https://arxiv.org/abs/2611.13925) | OpenRE-Bench: A Benchmark Harness for Multi-Agent Requirements Engineering with Mined GitHub Issues |
| 2026-10-07 | [2610.10628](https://arxiv.org/abs/2610.10628) | Agent4RE: A Self-Refining Multi-agent Framework for End-to-End Software Requirements Engineering and Benchmarking |
| 2026-09-04 | [2609.05692](https://arxiv.org/abs/2609.05692) | Regret Dominates Surprise: Design-Time Requirements Engineering for Agentic-AI Safety |
| 2026-06-24 | [2606.25550](https://arxiv.org/abs/2606.25550) | On the Viability of Requirements Generation From Code: An Experience Report |
| 2026-05-07 | [2605.05828](https://arxiv.org/abs/2605.05828) | From Chat to Interview: Agentic Requirements Elicitation with an Experience Ontology |
| 2026-02-20 | [2602.18306](https://arxiv.org/abs/2602.18306) | ReqElicitGym: An Evaluation Environment for Interview Competence in Conversational Requirements Elicitation |
| 2026-01-08 | [2601.04556](https://arxiv.org/abs/2601.04556) | 4D-ARE: Bridging the Attribution Gap in LLM Agent Requirements Engineering |

### 成本与路由（4 篇）

| 日期 | arXiv | 标题 |
|---|---|---|
| 2026-08-03 | [2608.02582](https://arxiv.org/abs/2608.02582) | ACEM: A Cost Estimation Model for Agentic Software Engineering |
| 2026-06-30 | [2607.00053](https://arxiv.org/abs/2607.00053) | SWE-Router: Routing in Multi-turn Agentic Software Engineering Tasks |
| 2026-04-08 | [2604.07494](https://arxiv.org/abs/2604.07494) | Triage: Routing Software Engineering Tasks to Cost-Effective LLM Tiers via Code Quality Signals |
| 2026-01-20 | [2601.14470](https://arxiv.org/abs/2601.14470) | Tokenomics: Quantifying Where Tokens Are Used in Agentic Software Engineering |

### 治理与问责（6 篇）

| 日期 | arXiv | 标题 |
|---|---|---|
| 2026-12-21 | [2612.35810](https://arxiv.org/abs/2612.35810) | On the Relationship Between Behavioural Instruction Artifacts and Requirements in LLM-Based Systems |
| 2026-11-08 | [2611.11455](https://arxiv.org/abs/2611.11455) | Coding Agents Propagate Vulnerabilities in Code Bases |
| 2026-08-21 | [2608.23610](https://arxiv.org/abs/2608.23610) | From Traceability to Justifiability: Accountability Structures in Agentic Software Engineering |
| 2026-08-16 | [2608.15678](https://arxiv.org/abs/2608.15678) | Where Accountability Lives: Mapping Human Responsibility to Workflow Artifacts in Agentic Software Development |
| 2026-07-17 | [2607.15769](https://arxiv.org/abs/2607.15769) | Making Agent-Mediated Contributions Governable: A Project-Level Governance Manifest for Open-Source AI Collaboration |
| 2026-07-01 | [2607.01087](https://arxiv.org/abs/2607.01087) | Cheap Code, Costly Judgment: A Case Study on Governable Agentic Software Engineering |

### 多智能体框架与工业报告（5 篇）

| 日期 | arXiv | 标题 |
|---|---|---|
| 2026-12-09 | [2612.15607](https://arxiv.org/abs/2612.15607) | Rebuilding an Enterprise Software Development Lifecycle Around Coding Agents: An Industrial Experience Report from the London Specialty Insurance Market |
| 2026-05-18 | [2605.18461](https://arxiv.org/abs/2605.18461) | One Developer Is All You Need: A Case Study of an AI-Augmented One-Person Squad in a Brownfield Enterprise |
| 2026-02-01 | [2602.01465](https://arxiv.org/abs/2602.01465) | Agyn: A Multi-Agent System for Team-Based Autonomous Software Engineering |
| 2025-11-04 | [2511.02399](https://arxiv.org/abs/2511.02399) | Towards Iterative End-to-End Software Development: A Feature-Driven Multi-Agent Framework |
| 2025-10-03 | [2510.03463](https://arxiv.org/abs/2510.03463) | ALMAS: an Autonomous LLM-based Multi-Agent Software Engineering Framework |
