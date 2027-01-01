# 三篇论文的投稿前置要求与分工清单

> 日期：2026-12-31 ｜ 作者：lead（DSH）｜ 适用：T1（FSE 2027 Industry）、T2（ASE 2027 Research）、T7（arXiv cs.SE）
> 论文源码：`docs/research/papers/{t1-fse2027-industry,t2-ase2027,t7-arxiv}/main.tex`，共享引用 `papers/shared/refs.bib`（70 条，全部经 arXiv API 核验）
> 信息来源见文末；所有截止日期以 AoE 为准，**投稿前请重新打开征稿页核对**。

---

## 0. 一页结论

| 论文 | 目标 | 截止 | 距今 | 当前状态 | 我无法完成、需你处理的关键动作 |
|---|---|---|---|---|---|
| **T7** 经验报告 | arXiv cs.SE 预印本 | 无截止 | — | **PDF 已编译**（10 页，零未定义引用） | **arXiv 账户与 endorsement**（2026-01 新规）、作者信息、license 选择、上传与 PDF 预览、AI 使用声明确认 |
| **T1** 旗舰长文 | FSE 2027 Industry（长文 10+2 页，深圳 7/12–16） | **2027-01-23 AoE** | **23 天** | **PDF 已编译**（7 页 review 模式，零未定义引用；余量给图表） | HotCRP 账户、ORCID、作者/单位、ACM Open 资格确认（APC $250/$350）、至少一位作者注册会议 |
| **T2** 验证与裁决 | ASE 2027 Research（IEEEtran 10+2 页，双盲，El Paso 10/24–28） | 摘要 **2027-03-04**；全文约一周后（核对） | ~9 周 | **PDF 已编译**（5 页，零未定义引用；RQ3 待 P2 消融臂数据，补入后约 7–8 页） | 决定是否跑 P2 消融（约需预算与时间）；双盲合规复核；HotCRP 账户 |

**三条需要你现在就决定的岔路**：
1. **T1 是否赶 1 月 23 日**。初稿已在，但 D2「硬门拦截计数」与 D6「消融臂结果」两项数据补不齐；现在的稿子已按「只报基线、明示局限」写法处理，可以投。若赶不上，备选是 ICSE 2028 SEIP（预计 2027-10，未公布）或 EMSE 期刊（随时）。
2. **T2 的 RQ3 是否等 P2 消融**。没有臂结果，T2 是「机制 + 基线 + 噪声底线」的论文，审稿人可能认为 RQ3 缺答；有臂结果才是完整的技术论文。P2 需要跑实验（费用与时间见 §4）。
3. ~~TeX 编译环境~~ **已解决**（2026-12-31 16:00）：Docker 拉取因网络限速失败（4 小时后层损坏），改为 apt 安装 TeX Live 2021 最小集（625 MB）。注意：默认阿里云镜像被限速到 ~100 KB/s，我用临时 sources 文件切到中科大镜像（~20 MB/s），**未改动**系统 `/etc/apt/sources.list`；若你日后 apt 慢，可考虑同样切换。

---

## 1. arXiv 前置要求（T7）

### 1.1 账户与 endorsement（最大的卡点）
- **账户**：需要一个 arXiv 账户，**建议绑定机构邮箱**。账户创建与邮箱验证只能由你完成。
- **Endorsement 新规（2026-01-21 生效）**：机构邮箱**不再**单独构成资格。首次向某类别投稿的新作者，须满足二者之一：
  - **路径一**：机构邮箱 **且** 在该类别的 endorsement domain 内已有自己署名并被 arXiv 接收的论文（cs.SE 属于 `cs` domain）。如果你之前没有 arXiv 论文，走不通。
  - **路径二**：由同 domain 的既有 arXiv 作者**个人背书**（endorser 通过 arXiv 的 endorsement 页面为你的论文代码背书）。arXiv 工作人员不提供也不豁免背书。
  - 来源：[Attention Authors: updated endorsement policy](https://blog.arxiv.org/2026/01/21/attention-authors-updated-endorsement-policy/)、[Endorsement help](https://info.arxiv.org/help/endorsement.html)。
  - **你需要做的**：确认你是否已有 cs domain 的 arXiv 论文；若没有，联系一位有 cs 背书权限的作者（导师 / 合作者 / 同领域作者），把 arXiv 给你的 endorsement code 发给对方。
- **类别**：`cs.SE`（Software Engineering；覆盖 design tools、software metrics、testing and debugging、programming environments）。可加交叉类别 `cs.AI`。cs.AI 若是新投还需 `cs` domain 背书——同一个 domain，一次背书即可。
- **审核**：提交后进入 moderation 队列，通常数日；公告时间通常为美东周日–周四 20:00。审核沟通只能由账户持有人进行。

### 1.2 内容政策
- **生成式 AI 使用披露**（必须）：arXiv 要求披露对复杂 AI 工具的重要使用；**AI 不能署名**；作者对全部内容负责。2026-05 起 cs 板块明确：发现**未核查的 LLM 输出**（虚构参考文献、LLM 元注释如「请填入实际数据」）可处以**一年禁投**。T7 已写「Generative AI use」声明段；`refs.bib` 的 70 条全部经 arXiv API 核验，**没有**手写引用；非 arXiv 来源（DORA / LinearB / Faros / Anthropic playbook）我**没有**放入 bib，正文也未引用——若你想加，必须先核实 URL 与报告名。来源：[arXiv moderation policy](https://info.arxiv.org/help/moderation/index.html)。
- **原创性与版权**：提交即声明你有权授予 license；预印本不违反后续场刊政策（FSE 2027 明确允许 arXiv 预印本）。
- **License 选择**（提交时选，不可撤回）：arXiv 非独占 license（最保守，保留所有后续选项）、CC BY、CC BY-SA、CC BY-NC-SA、CC BY-NC-ND、CC0。建议 **非独占 license**，等场刊接收后再按其要求处理。来源：[arXiv License Information](https://info.arxiv.org/help/license/index.html)。

### 1.3 格式与编译
- **必须提交 TeX 源码**（有源码时不得只传 PDF）；arXiv 用 TeX Live 2025/2023 处理，支持 `pdflatex` / `xelatex`；提交过程中**必须在线预览 arXiv 生成的 PDF** 才能完成提交。
- 包内须含：`main.tex`、`refs.bbl`（或 `.bib`）、所有图与样式；相对路径、文件名大小写敏感；不要依赖外部样式。
- T7 用 `article` + `natbib` + `unsrtnat`，无特殊样式，兼容性最好。

### 1.4 我已完成 / 不能完成
| 动作 | 状态 |
|---|---|
| 写 LaTeX 初稿、可溯源数据脚本、核验 70 条引用、AI 披露草稿 | ✅ 已完成 |
| 本地编译出 PDF 并检查 | ✅ 已完成（三篇零未定义引用，首页版式已目检） |
| 创建账户、验证邮箱、背书、选 license、上传、在线预览、与审核沟通 | ❌ **只能由你完成** |
| 确认作者列表、顺序、单位、通讯作者 | ❌ 只能由你决定 |
| 确认 AI 披露措辞属实（「作者核对了每一条主张」） | ❌ 只能由你确认 |

---

## 2. FSE 2027 Industry Papers（T1）

来源：[FSE 2027 Industry Papers CFP](https://conf.researchr.org/track/fse-2027/fse-2027-industry-papers)。

| 项目 | 要求 |
|---|---|
| **截止** | **2027-01-23 AoE**；通知 2027-03-20；camera-ready 2027-04-03；会议 2027-07-12～16，深圳 |
| **页数** | 长文 10 页正文 + 2 页参考文献；短文 5+1。T1 按长文写 |
| **模板** | ACM `acmart` sigconf（FSE 2027 Format and Submission Guidelines） |
| **匿名** | **可选**（「can be double-blind, but do not have to be」）。T1 写为非匿名，作者块留占位 |
| **语言** | 英文 |
| **投稿系统** | HotCRP：`https://fse2027-industry.hotcrp.com` |
| **重复投稿** | 不得同时在其他审稿期刊/会议审稿中；**明确允许 arXiv 等非审稿预印本**；须遵守 ACM 抄袭与同时投稿政策；chairs 会比对重叠审稿期的会议 |
| **ORCID** | 所有作者应取得 ORCID；至少一位作者发表时必须有 |
| **APC** | ACM 全面开放获取：ACM Open 机构无需 APC；FSE 2027 临时补贴后 **$250（ACM/SIG 会员）/ $350（非会员）**，豁免罕见 |
| **注册** | 至少一位作者注册会议才入 proceedings |
| **评审标准** | 工业应用；超越实践现状的程度；**教训的清晰度与数据支撑**；结果的普适性 |
| **AI 政策** | ACM 政策：生成式 AI 不得署名；使用应披露（T1 已含声明段；camera-ready 时按 ACM 模板加 CCS 概念与 keywords） |

**你需要做的**：HotCRP 账户；ORCID；作者/单位/邮箱填入 `main.tex` 作者块；确认单位是否在 ACM Open；决定是否赶截止；至少一位作者计划注册；camera-ready 时签 ACM 版权表单；填 CCS concepts / ACM reference format（模板会要）。

**与 T7 的关系（必须处理）**：T7 上 arXiv 后，T1 投稿时应**引用 T7 预印本**，且两文正文不应大段逐字重合。当前两稿是分别撰写的，但数据表（git / 49 SPEC / run outcomes）相似；我建议 T1 的表格保留并注明「same dataset as the preprint」，叙述文字保持差异。ACM 对作者自己的预印本按 prior work 处理，一般允许，但查重报告会标出。

---

## 3. ASE 2027 Research Papers（T2）

来源：[ASE 2027 Research Papers CFP](https://conf.researchr.org/track/ase-2027/ase-2027-research-track)。

| 项目 | 要求 |
|---|---|
| **截止** | 摘要 **2027-03-04**；全文约一周后（**请核对**征稿页）；会议 2027-10-24～28，El Paso |
| **页数** | 10 页正文（含图表附录）+ 2 页参考文献与 Data Availability |
| **模板** | **IEEEtran** `\documentclass[10pt,conference]{IEEEtran}`，不加 `compsoc`（ASE 2027 轮到 IEEE 模板，与 2026 的 acmart 不同） |
| **匿名** | **强制双盲**：正文无作者与单位；自引用第三人称；**不得放暴露身份的 URL（工具、数据集）**。T2 已匿名化（系统名用 `\sys` 占位，无 URL），camera-ready 时换回真名并加 artifact 链接 |
| **预印本** | arXiv 预印本一般允许，但请核对 ASE 2027 CFP 的具体措辞；若 T2 也上 arXiv，注意不要主动宣传 |
| **AI 政策** | IEEE 政策：AI 不得署名；使用应披露（T2 已含摘要级声明，camera-ready 时补 Acknowledgments 段） |

**你需要做的**：HotCRP 账户；核对全文截止；双盲合规复核（我已自查：无作者、无 URL、无「our prior work」式自引）；决定 RQ3 是否等 P2；camera-ready 时 IEEE 版权表单。

---

## 4. 数据缺口与补齐代价（影响 T1/T2 能否按时投）

| 缺口 | 用于 | 补齐方式 | 代价 | 建议 |
|---|---|---|---|---|
| **D6 P2 消融臂结果**（至少 `wo_verify_engine`、`wo_attribution`） | T2 RQ3；T1 §VI-C | 用 fenix-sdlc-evolution 既有 `run_batch.py` 跑 P2 批次 | 每臂 30 格 × 1–3 次；参照 P1 基线 45 条记录花 $488，两臂约 **$300–600**，1–3 天墙钟 | **T2 必需**（否则 RQ3 无答）；T1 可选 |
| **D2 硬门拦截计数** | T1 §V-D；T7 §IV | 日志窗口 10/24–12/31 可做代理统计（`inconclusive` 174 行、`blocked-env` 89 行、`judge_rerun_cap` 27 行、`deliverable_gate` 9 行），但各门日志粒度不一 | 1–2 天人工核对日志模板 | 当前稿子已写「不做估计」；若补，只在附录给代理计数并注明口径 |
| **D8 行为元组溯源** | T1/T2 Threats | 落地前一份报告的 R8 | 1 个 fast-track SPEC | 投稿前落地可把「未记录 provenance」从威胁改成已修复；不落地也不阻塞 |
| **非 arXiv 引用**（DORA / LinearB / Faros / Anthropic playbook） | why.html 的外部证据 | 核实报告名与 URL 后手写 `@misc` | 1 小时 | 核实后可加；未核实**不要**加（arXiv 虚构引用处罚） |
| **图表** | 三篇 | why.html 的视觉语言可复用；需重绘为 PDF/PNG | 1–2 天 | T7 可无图先投；T1 建议 3 张图（前提反转 / 三权分立 / 消融设计） |

---

## 5. 三篇之间的政策风险与处理

| 风险 | 说明 | 处理 |
|---|---|---|
| **dual submission** | ACM/IEEE 禁止「同一篇论文」同时在两个审稿场地。T1（FSE Industry）与 T2（ASE Research）若同时在审，须是**不同贡献**的论文 | T1 = 系统 + 实践证据 + 消融协议；T2 = 验证链机制 + 实证研究。两稿已按此分工；投稿时互相引用（T2 可引 T7 预印本） |
| **文本重合** | 查重工具会标出 arXiv 预印本与投稿稿的重合 | T7 与 T1 的数据表相似是合理的；叙述文字分别撰写。投稿前用 iThenticate 类工具自查 |
| **双盲泄露** | T2 若引用 T7 预印本会暴露身份 | T2 用「a companion preprint」第三人称引用，或等 camera-ready 再引 |
| **自举偏差** | 审稿人会质疑「开发者即作者、项目即产品」 | 三稿都已写进 Threats；T1 的 Discussion「What it does not support」段直接回应 |

---

## 6. 时间线（倒排）

```
2027-01-07  T7 编译通过 → 你处理账户/背书 → 上传 arXiv（留 1 周审核缓冲）
2027-01-10  T1 作者信息填入、图表、iThenticate 自查
2027-01-16  T1 内部评审一轮（可找 1–2 位同行）
2027-01-22  T1 提交 HotCRP（截止 01-23 AoE）
2027-01-23  决定 T2 是否跑 P2 消融（预算批准）
2027-02-01  P2 消融启动（若批准）
2027-02-20  P2 结果入 T2 RQ3
2027-03-04  T2 摘要截止
2027-03-11  T2 全文截止（核对）
2027-03-20  FSE 通知
2027-04-03  T1 camera-ready
2027-10     ICSE 2028 SEIP 预计截止（备选）
```

---

## 7. 我能做 / 不能做（总表）

**我能做（已做或可继续）**
- 写作与修改三篇 LaTeX；补数据脚本；核验 arXiv 引用；双盲合规自查；按审稿意见修订
- 用 Docker `texlive/texlive` 编译 PDF（镜像拉取中）；若镜像不可用，可改为 `apt install texlive-*`（需你同意系统级安装）
- 跑 P2 消融批次（需你批准预算）；统计硬门代理计数；绘制图表
- 起草 cover letter、AI 披露、response-to-reviewers

**只能由你做**
- arXiv：账户、邮箱、背书、license、上传、在线预览、审核沟通
- 场刊：HotCRP/ScholarOne 账户、ORCID、作者/单位、版权表单、APC/注册付费、参会
- 事实确认：作者列表与顺序；自举起始日期（git 首提交 2026-08-16 是「迁移至独立工程」，实际自举可能更早——T7/T1 写的是「since August 2026」，请核对）；团队规模；是否公开项目名；AI 披露措辞是否属实
- 决定：T1 是否赶 1/23；T2 是否等 P2；三篇的引用关系与投稿顺序

---

## 8. 信息来源
- arXiv endorsement 新规：https://blog.arxiv.org/2026/01/21/attention-authors-updated-endorsement-policy/ ｜ https://info.arxiv.org/help/endorsement.html
- arXiv 内容政策：https://info.arxiv.org/help/moderation/index.html ｜ https://info.arxiv.org/help/license/index.html ｜ https://info.arxiv.org/help/submit_tex.html
- cs.SE 类别：https://arxiv.org/archive/cs.DS（Computer Science 分类页）
- FSE 2027 Industry：https://conf.researchr.org/track/fse-2027/fse-2027-industry-papers ｜ 日期：https://conf.researchr.org/dates/fse-2027
- ASE 2027 Research：https://conf.researchr.org/track/ase-2027/ase-2027-research-track
- ICSE 2027 SEIP（已截止 2026-10-23）：https://conf.researchr.org/track/icse-2027/icse-2027-seip ｜ ICSE 2028 单周期（摘要 2027-06-23 / 正文 2027-06-30）来自第三方整理，**请以 ICSE 2028 官网为准**
- EMSE（Springer）投稿指南（LLM 不得署名、使用须在 Methods 或适当处说明）：https://link.springer.com/journal/10664/submission-guidelines
- IEEE Software CFP：https://www.computer.org/digital-library/magazines/so/cfp-ieee-software
