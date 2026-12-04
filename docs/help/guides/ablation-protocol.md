# 消融实验协议（fenixd 机制级自证）

> 状态：**已定稿**（v2，2026-12-04，随 build-ablation-eval-harness SPEC 实现定稿；
> 目录/命令/字段名以 `evaluation/` 实现为准）。
> 动机：fenixd 与 arXiv 2605.25665（Meta-Engineering Harnesses）同范式，但缺 HoH（arXiv 2609.01481）式的机制级消融证据。本协议把「机制有效」变成可复现测量。
> 冒烟证据：`evaluation/smoke_report.md`（4 格端到端 + 基架缺陷修复清单）。

## 0. 尺子原则（最关键约束）

被消融机制不得同时是尺子。本协议的尺子分三级：

1. **Path 2 冻结场景尺**：每个重放任务的验收场景 = 该 SPEC 归档时的 `verification-report.md` 场景表。它在任何消融实验之前就已冻结入库（fenixd 主树 `spec/archive/<dir>/`），构造上外在于所有消融臂——所有臂用同一把尺，无污染。冻结尺**不注入患者沙箱**（防答案泄漏），判定器从归档目录直接读取。
2. **Path 1 外部尺**：SWE-bench Verified 的 FAIL_TO_PASS / PASS_TO_PASS，官方判定语义，与 fenixd 完全独立。
3. **归因校准尺**：A 组任务的 ground truth = 归档人工裁决记录（arbiter_ledger / dispute_audits / admin_alerts_archive 的 signal_type）。消融臂的归因输出与其一致性 = 校准指标。此尺只用于归因机制评估（P1+ 周期级，P0 未接台账）。

## 1. 外科医生 / 患者分离

- **患者（patient）**：被测任务环境。Path 2 = fenixd 历史合并提交的父提交检出（30/30 精确锚点见 `data/path2/snapshot_manifest.json`，构建：`python3 evaluation/build_sandboxes.py`）；Path 1 = SWE-bench base_commit 检出 + environment_setup_commit 依赖装配（构建：`python3 evaluation/run_swebench.py --instance <id>`）。
- **外科医生（surgeon）**：当前 fenixd 检出（commit 钉扎 `surgeon_base_commit` 进 arms.yaml 与每条运行记录）+ 消融臂。外科医生驱动 daemon 在患者沙箱上完成实现-验证-合流全流程（`python3 evaluation/run_replay.py --arm <臂> --spec <spec>`）。patch 臂打在**外科医生检出副本**（`evaluation/sandboxes/_surgeon/` 下的临时 worktree）上，患者树与主树零接触；沙箱经 `.fenix/` 原生软链安装模型加载外科医生代码。
- 患者只读纪律：患者树不得手改，一切改动经外科医生车道。
- P 期知识快照钉扎：按 manifest 条目 `knowledge_tree` 白名单从 **patient 提交**提取回置（`knowledge_n=0` 的 Sep 患者写 `knowledge_absent: true` 跳过）。**禁止用 anchor（合并后）知识态回置**——anchor 树可能已含本 SPEC 的蒸馏结论，等于给患者发答案；patient 上缺失的白名单文件如实记录不回退（`sandbox-meta.json` 的 `knowledge_missing`）。
- 沙箱卫生（基架级，非臂语义）：构建器统一关闭沙箱内 admin 周期任务（`admin.enabled` / `code_review` / `code_review_fix` / `self_review`——冒烟实锤它们会抢占重放窗口）；重放强制 `gates.approve_mode=manual`（重放不 push 远程；判定尺在 verified 阶段产出，无需 push）。

## 2. 消融臂（6 臂，arms/arms.yaml 为唯一事实源）

| 臂 | 关闭机制 | 方式 | 可度量任务集 |
|---|---|---|---|
| baseline | 无（对照组） | — | 全部 60 |
| wo_attribution | judge 四分类归因 | patch（退化为二元 pass/fail + 撤销证据要件门，target `core/verdict_check.py`） | R/A 组 20 |
| wo_verify_engine | 零 LLM 确定性引擎 | patch（强制 LLM 判定路径 = use_new_verifier 强制 false，target `core/pm_engine/engine.py`） | Path 2 全部 |
| wo_regression | 回归闸门 | cfg（`admin.regression.enabled=false`） | 有下游触碰任务 |
| wo_distill | 归档蒸馏 | patch（approve_push 蒸馏派发点摘除） | knowledge_n>0 的 18 条（按 manifest 实测） |
| vanilla_fasttrack | 并行出题 + spec-review 车道 | cfg（`verify.parallel_planning=false` + `gates.spec_review_mode=never`） | 全部 |

patch 制作与校验：在 fenixd 外科医生检出 HEAD 上精确替换后 `git diff` 导出；每个 patch
做「未应用态正向 check → 应用 → 已应用态反向 check → 反向还原 → 再正向 check」双向幂等
序列，sha256 与校验结论记进 arms.yaml 头注释。臂清单/描述/适用任务集以 arms.yaml 为准
（`python3 evaluation/run_replay.py --list-arms`）。

不重跑 HoH 已证两臂（warm-start≈fenixd merge-back、evidence feedback≈judge→blocked 回流）：HoH 消融已分别给出 −7.85 / −6.28，fenixd 预算花在独有机制上。

## 3. 卫生条件（照抄 HoH 纪律，操作化到实现）

1. 每格（任务 × 臂）一次运行；infra 失败（网络/配额/环境装配/超时）允许替换重跑一次并在运行记录标记 `rerun: true`（SWE-bench 执行器对沙箱的 rerun 语义 = 删除重建，保证从 base_commit 出发）。
2. 冻结清单：外科 commit（`surgeon_commit`）、臂定义 sha256（`patch_sha256`）、配置（`config_sha256`，覆盖后实际落盘哈希）、模型路由（`model_routing.subagent_model`）——全部**内嵌进每条运行记录**（`evaluation/runs/<spec>.<arm>.<ts>.json`）；跨格汇总清单（runs/manifest.json）在 P1 全量启动前生成。
3. 沙箱运行记录带 arm 标签；禁止跨臂挑优后改协议再跑（协议修订=新一轮，两轮结果都报告）。
4. 知识快照钉扎：见 §1（patient 提交提取，防答案泄漏）。
5. 判定器只读产物与运行记录，不读外科医生内部状态（`--rejudge` 可对既有运行记录独立复跑判定器验证）。
6. SPEC 注册起点 = ready（冻结四件套直接入沙箱状态机，跳过 drafted 晋升 lint；运行记录 `replay_start_status: ready` 留痕）——重放起点定义为实现派发。

## 4. 判定

- Path 2：场景名级 pass/fail 集合比对归档冻结尺；**verdict=pass ⇔ 冻结 pass 集在重放全部保持**（冻结 fail 转 pass 视为改善，不惩罚）。输出 verdict / scenario_results / rounds / tokens / wallclock。场景表解析兼容两代渲染器表头（3 列/5 列，状态列动态探测）。
- Path 1：F2P 全过且 P2P 零回归才 verdict=pass；P2P 中官方数据杂项（如 django 实例的 `#15789`）标 `unmatched` 剔除，与官方 log 解析器同口径。
- 重放判定不过 ≠ 基架失败；基架失败 = 运行记录缺失 / 判定器无法产出 / 沙箱构建不完整。重放不过本身是保真度信号（历史 SPEC 在患者树上的可重 derive 性）。

## 5. 统计与预注册判定规则

- 配对 bootstrap（B=10000，重采样任务格，固定种子 42）：`python3 evaluation/bootstrap_ci.py`。
- 预注册规则（`bootstrap_ci.py` 文件头冻结）：主指标差 ≥2 且 CI 不跨零 → 机制显著保留；否则降级为 fast-track 证据（框架裁剪候选），不追问 p 值、不换指标重试。
- 预算对齐双口径（`aggregate_metrics.py` 的 `budget_aligned_comparison` 字段）：`pass_rate_at_equal_token`（统一预算 B=全臂 token 全局 P50 内的通过率）与 `cost_per_pass`（总 token/通过格数，等通过率方向的成本端点）。两口径并陈不互相替代。

## 6. 分期

- **P0（本 SPEC，已完成）**：基架构建 + 冒烟 4 格（2 重放 baseline + 2 SWE-bench baseline），`evaluation/smoke_report.md` 为端到端证据。冒烟窗口约束：重放格 570s（工具上限），未达验证段；完整消融每格预算 ≥3600s。
- **P1**：baseline × 60 全量，建立基线分布与难度分层；生成 runs/manifest.json 冻结清单；接通周期级台账指标（§度量字典周期级段）。
- **P2**：臂矩阵（每臂 × 可度量任务集），按臂预算分批。
- **P3**：绿地消融（黄金标尺外部验收套件，10–15 绿地任务人工验收）——独立 SPEC，需人工参与标尺制作。

## 7. 已知局限（诚实声明）

- Path 2 重放的患者树是历史提交，OS/依赖漂移可能影响部分 Sep 任务（记录环境装配差异，不沉默重试）。
- 归因校准尺的标签粒度受历史台账字段限制（signal_type 粗于四分类），校准指标是近似一致率。
- 单患者仓（fenixd）+ 单外部尺（SWE-bench），跨项目泛化结论超出本协议范围。
- Path 2 重放 token 计数来自沙箱 STATE.md 的 `_tokens_in/_tokens_out`（daemon 收口快照）；daemon 被超时收口且 Retry 回写后快照可能无锚点（冒烟格 2 实测 tokens=null）——完整消融轮按格终态读取规避。
