# 消融实验协议（fenixd 机制级自证）

> 状态：v1 讨论稿，随 build-ablation-eval-harness SPEC 实现定稿（以实现为准修订目录/命令/字段名）。
> 动机：fenixd 与 arXiv 2605.25665（Meta-Engineering Harnesses）同范式，但缺 HoH（arXiv 2609.01481）式的机制级消融证据。本协议把「机制有效」变成可复现测量。

## 0. 尺子原则（最关键约束）

被消融机制不得同时是尺子。本协议的尺子分三级：

1. **Path 2 冻结场景尺**：每个重放任务的验收场景 = 该 SPEC 归档时的 `verification-report.md` 场景集。它在任何消融实验之前就已冻结入库，构造上外在于所有消融臂——所有臂用同一把尺，无污染。
2. **Path 1 外部尺**：SWE-bench Verified 的 FAIL_TO_PASS / PASS_TO_PASS，官方判定语义，与 fenixd 完全独立。
3. **归因校准尺**：A 组任务的 ground truth = 归档人工裁决记录（arbiter_ledger / dispute_audits / admin_alerts_archive 的 signal_type）。消融臂的归因输出与其一致性 = 校准指标。此尺只用于归因机制评估。

## 1. 外科医生 / 患者分离

- **患者（patient）**：被测任务环境。Path 2 = fenixd 历史合并提交的父提交检出（30/30 精确锚点见 `data/path2/snapshot_manifest.json`）；Path 1 = SWE-bench base_commit 检出 + environment_setup_commit 环境。
- **外科医生（surgeon）**：当前 fenixd 检出（commit 钉扎进每次运行清单）+ 消融臂。外科医生驱动 daemon 在患者沙箱上完成实现-验证-合流全流程。
- 患者只读纪律：患者树不得手改，一切改动经外科医生车道（fenixd 的 worktree 隔离天然满足）。
- P 期知识快照：患者检出自带该提交的 `spec/knowledge/` 树；Sep 患者无知识系统（knowledge_n=0），蒸馏臂不可度量，自动排除。

## 2. 消融臂（6 臂）

| 臂 | 关闭机制 | 方式 | 可度量任务集 |
|---|---|---|---|
| baseline | 无 | — | 全部 60 |
| wo_attribution | judge 四分类归因 | patch（退化为二元 + 撤证据要件门） | R/A 组 20 |
| wo_verify_engine | 零 LLM 确定性引擎 | patch（强制 LLM 判定路径） | Path 2 全部 |
| wo_regression | 回归闸门 | cfg（admin.regression.enabled=false） | 有下游触碰任务 |
| wo_distill | 归档蒸馏 | patch（蒸馏停用） | knowledge_n>0 的 20 条 |
| vanilla_fasttrack | 并行出题 + spec-review 车道 | cfg（全派发走 fast-track） | 全部 |

不重跑 HoH 已证两臂（warm-start≈fenixd merge-back、evidence feedback≈judge→blocked 回流）：HoH 消融已分别给出 −7.85 / −6.28，fenixd 预算花在独有机制上。

## 3. 卫生条件（照抄 HoH 纪律）

1. 每格（任务 × 臂）一次运行；infra 失败（网络/配额/环境装配）允许替换重跑一次并在运行记录标记 `rerun: true`。
2. 冻结清单：外科 commit、臂定义、配置、模型路由、数据集 commit，实验前落盘 `runs/manifest.json`。
3. 沙箱运行记录带 arm 标签；禁止跨臂挑优后改协议再跑（协议修订=新一轮，两轮结果都报告）。
4. 知识快照钉扎：患者知识态 = 患者提交的树，禁止用当前知识页（已含被蒸馏结论 = 答案泄漏）。
5. 判定器只读产物与运行记录，不读外科医生内部状态。

## 4. 判定

- Path 2：场景名级 pass/fail 集合比对归档冻结尺；输出 verdict / rounds / tokens / wallclock / attribution_dist。
- Path 1：F2P 全过且 P2P 零回归才 verdict=pass。
- 重放判定不过 ≠ 基架失败；基架失败 = 运行记录缺失 / 判定器无法产出 / 沙箱构建不完整。重放不过本身是保真度信号（历史 SPEC 在患者树上的可重derive性）。

## 5. 统计与预注册判定规则

- 配对 bootstrap（B=10000，重采样任务格，固定种子 42）输出均值差 95% CI。
- 预注册规则：主指标差 ≥2 且 CI 不跨零 → 机制显著保留；否则降级为 fast-track 证据（框架裁剪候选），不追问 p 值、不换指标重试。
- 预算对齐双口径：等 token 预算下的通过率、等通过率下的 token。HoH 基线样式（HoH@2 64.84@5.67M vs 朴素三遍 58.24@6.33M）。

## 6. 分期

- **P0（本 SPEC）**：基架构建 + 冒烟 4 格（2 重放 baseline + 2 SWE-bench baseline）。
- **P1**：baseline × 60 全量，建立基线分布与难度分层。
- **P2**：臂矩阵（每臂 × 可度量任务集），按臂预算分批。
- **P3**：绿地消融（黄金标尺外部验收套件，10–15 绿地任务人工验收）——独立 SPEC，需人工参与标尺制作。

## 7. 已知局限（诚实声明）

- Path 2 重放的患者树是历史提交，OS/依赖漂移可能影响部分 Sep 任务（记录环境装配差异，不沉默重试）。
- 归因校准尺的标签粒度受历史台账字段限制（signal_type 粗于四分类），校准指标是近似一致率。
- 单患者仓（fenixd）+ 单外部尺（SWE-bench），跨项目泛化结论超出本协议范围。
