# 消融实验协议（fenixd 机制级自证）

> 状态：**v2.1**（2026-12-14，P1 baseline 前置修订；v2 定稿于 2026-12-04 随 build-ablation-eval-harness）。
> 目录/命令/字段名以 `evaluation/` 实现为准。v2.1 修订动机见 §0.1（尺子零灵敏度缺陷）与 §1.1（基点错位）。
> 冒烟证据：`evaluation/smoke_report.md`（12-04，v2 尺子）· `evaluation/runs/batch_resmoke_v21/`（12-14，v2.1 尺子重冒烟）。

## 0. 尺子原则（最关键约束）

被消融机制不得同时是尺子。本协议的尺子分三级：

1. **Path 2 冻结尺（v2.1）**：场景集 = 原始运行实际冻结的 `test_scenarios.json`（来源：生产 daemon `.fenix/verify-progress/<spec>/`，30/30 在场），期望状态 = 引擎末轮 `report.json` 的逐场景状态。二者由 `data/path2/freeze_rulers.py` 冻结入库到 `data/path2/rulers/<spec>/`（`test_scenarios.json` / `_scenarios_full.json` / `expected.json`），汇总 `rulers_index.json`。
2. **Path 1 外部尺**：SWE-bench Verified 的 FAIL_TO_PASS / PASS_TO_PASS，官方判定语义，与 fenixd 完全独立。注意 Path 1 执行器用内联临时 prompt（不经过 agents/*.md），**对 agent prompt 实验不敏感**，仅作模型路由标尺。
3. **归因校准尺**：A 组任务的 ground truth = 归档人工裁决记录（arbiter_ledger / dispute_audits / admin_alerts_archive 的 signal_type）。P0 未接台账。

### 0.1 v2.1 修订：为什么冻结集必须注入沙箱

- v2 尺子 = 「归档 verification-report.md 场景表 × 重放产出」的名级比对，且冻结尺不注入沙箱。两个致命缺口（12-14 前置核查发现）：
  1. **场景 ID 由 planner-plan（LLM）逐次发明**（SpecOS 文件无显式 id；报告 ID 形如 `skipalign-whitelist-prefix-hit`），重放重新出题必然产生不同 ID → 任何臂的冻结 pass 集都「全缺失」，尺子零灵敏度。
  2. **归档报告可能是中途 bug-found 轮**（Sep 期框架 verified 轮不重写报告）：R 组 10 条里 6 条归档表全 fail / 大半 fail，但 SPEC 均已 pushed 归档。
- v2.1 做法：沙箱预置冻结集 → 引擎在 testing 进入时走「场景冻结复用」路径（`core/pm_engine/verification/pipeline.py` `_load_frozen_or_escalate`，跳过重新出题）→ 重放执行的就是冻结 ID。期望状态取引擎末轮 `report.json`；报告含失败但 SPEC 已归档（pushed ⇒ 门禁要求终局全 pass）的任务标 `inferred_all_pass`（R 组 6 条），分析时分层/敏感性剔除。
- 旧 schema（Sep 期无 `kind` 条目，89 条）由 freeze_rulers 做确定性归一：按步骤动作推断 kind（api / cli / web）、run 步骤 `value→command`（与引擎读侧迁移同款）；contract_version 缺失（=1）→ 引擎 v1→v2 端口/URL 迁移。归一结果经钉扎检出引擎 `validate_scenario_dicts` 离线校验；非法条目（如无 `expected` 的 json_path「键存在」断言，add-code-review-agent 7 条）不进冻结集，留痕 `expected.json`。
- 答案泄漏评估：冻结集是**测试套件**而非实现；原运行中 planner-plan 与 implementer 并行、同路径落盘，implementer 本就可读——可见性对等。
- 可判定性前置（judge v2.1）：冻结尺缺失 → `framework-error`；`ruler_valid=false` → `ruler-invalid`；重放执行 ID 与冻结集零交集（引擎未消费冻结集）→ `ruler-mismatch`。三者均不计算 verdict（不进通过率分母），rc=1 排查。

## 1. 外科医生 / 患者分离

- **患者（patient）**：被测任务环境。Path 2 = fenixd 历史合并提交的父提交检出（30/30 精确锚点见 `data/path2/snapshot_manifest.json`，构建：`python3 evaluation/build_sandboxes.py --force --fenixd-root <钉扎检出>`）；Path 1 = SWE-bench base_commit 检出 + environment_setup_commit 依赖装配（`python3 evaluation/run_swebench.py --instance <id>`）。
- **外科医生（surgeon）**：fenixd 钉扎检出（`/mnt/docker-nvme/root/fenixd-eval-pinned`，hardlink clone，`surgeon_base_commit` 记入 arms.yaml 与每条运行记录）+ 消融臂。

### 1.1 v2.1 修订：全臂 worktree 钉扎 + 独立检出

- v2：baseline/cfg 臂直接用 fenixd 主树检出，HEAD ≠ 冻结基点即拒跑；而主树是带 daemon 的生产树（12-04 基点 `c7bb477b`，12-14 已漂移到 `da737dd95`）。v2.1：`prepare_surgeon` 对**全部臂**在 `--fenixd-root` 上建 detach worktree 钉扎到 `surgeon_base_commit`（patch 臂再叠加 `git apply`），基点漂移只告警。
- 钉扎检出**零 remote**（`git remote remove origin`）：沙箱 daemon 的 evolution 车道会尝试 `git push`（重冒烟实证），clone 自带 origin 会把 push 写进生产仓 refs；`run_batch.py` 对带 remote 的 `--fenixd-root` 拒跑（`--allow-remote` 放行），`run_replay.py` 告警。
- 所有 git 操作（患者 worktree、外科医生 worktree、沙箱 daemon 创建的 `fenix/*` 分支）都落在钉扎检出 `/mnt/docker-nvme/root/fenixd-eval-pinned` 的 refs 上，**生产树 /root/fenixd 的 .git 零接触**（12-04 版在主树留下了 24 条重放分支与 20 个 verify-snapshot worktree 注册，12-14 已清理分支；snapshot 目录 3.6G 为 daemon 验证证据，保留待人工处置）。
- 基点：`surgeon_base_commit = da737dd95467acd9050eba13370f6ef78907d55e`（用户批准；v1 agent prompt = 当前 prompt，作 agents_v2 实验对照）。三个 patch 在新基点重做双向幂等校验全 PASS；patch 语义是否仍完整关闭目标机制属 P2 臂生效性核查项。
- 患者只读纪律：患者树不得手改，一切改动经外科医生车道。
- P 期知识快照钉扎：按 manifest 条目 `knowledge_tree` 白名单从 **patient 提交**提取回置（`knowledge_n=0` 的 Sep 患者写 `knowledge_absent: true` 跳过）。**禁止用 anchor（合并后）知识态回置**。
- 沙箱卫生（基架级，非臂语义）：构建器统一关闭沙箱内 admin 周期任务（`admin.enabled` / `code_review` / `code_review_fix` / `self_review`）；重放强制 `gates.approve_mode=manual`（重放不 push 远程；判定尺在 verified 阶段产出）。
- 验证契约（v2.1）：患者提交已跟踪 `.fenix/verify.yaml` 的（26/30）保留不动（原运行即在该契约下验证）；未跟踪且冻结集含 web/api 场景的，按患者时代生成 serve/ready（v3 dashboard 需 npm 构建；Sep 期静态站无需构建）；纯 cli 场景集不生成。

## 2. 消融臂（arms/arms.yaml 为唯一事实源）

| 臂 | 关闭机制 | 方式 | 可度量任务集 |
|---|---|---|---|
| baseline | 无（对照组） | — | 全部 60 |
| wo_attribution | judge 四分类归因 | patch（退化为二元 pass/fail + 撤销证据要件门，target `core/verdict_check.py`） | R/A 组 20 |
| wo_verify_engine | 零 LLM 确定性引擎 | patch（强制 LLM 判定路径 = use_new_verifier 强制 false，target `core/pm_engine/engine.py`） | Path 2 全部 |
| wo_regression | 回归闸门 | cfg（`admin.regression.enabled=false`） | 有下游触碰任务 |
| wo_distill | 归档蒸馏 | patch（approve_push 蒸馏派发点摘除） | knowledge_n>0 的 18 条（按 snapshot_manifest 实测） |
| vanilla_fasttrack | 并行出题 + spec-review 车道 | cfg（`verify.parallel_planning=false` + `gates.spec_review_mode=never`） | 全部（v2.1 注：冻结集注入后并行出题本就短路、spec-review 在 ready 起点不触发——该臂在 Path 2 重放中近似 baseline，P2 需重审其可度量性） |
| bare_agent | fenixd daemon 全流程 + 外科医生车道 + 派发-实现-验证-修复循环 | external（`kind: external`，无 patch/cfg；`run_batch.py` 分派到 `evaluation/run_bare.py`） | 全部 Path 2（30 条） |

**裸 agent 对照臂（bare_agent，SPEC add-bare-agent-control-arm）**：评测集第一 duty 是回答「fenix 相对裸 coding agent 在同一任务上好在哪、贵在哪、在哪一族根本不需要」，本臂提供「无 fenix」对照。执行 = 在患者沙箱 worktree 内以裸 coding agent 单轮非交互执行（默认 Claude Code `-p`，可切 DSH `headless`），prompt 只含 SPEC 四件套路径与仓库说明，同预算（timeout / token 口径见记录字段）；不经 daemon、不写 `.fenix/`（判定器的注入写盘除外），`CLAUDE_CONFIG_DIR` 每 run 独立隔离（不加载宿主 harness 面）。判定复用 `run_replay.py --rejudge` 裸臂路径：判定器在产物树上注入冻结尺（覆盖写 pristine），验证引擎脱离 daemon 直调执行冻结场景，`ruler.status_source = engine`（判定不读取裸 agent 自述）；伪修复检测纳入 tests/ 已跟踪文件 diff 与冻结目录漂移（篡改尺子或改写 tests/ 后场景转 pass 的 pass 贬为 `fake-fix`，按不过计）。退出码 0/3/1/2 与重放一致；tokens 记录口径 = usage 事件 input + cache_creation + cache_read（输入侧全量）。

**v2.1 新增臂族（agent prompt 实验，用户批准的框架）**：`agents_v2a`（出处段移出 + 去重；**2026-12-15 已产出并通过门禁**：lint PASS、fenixd 全套件 12,105 过且零 v2a 引起的失败、patch 双向幂等 PASS——记录 `evaluation/agent_prompt/v2a/GATES.md`）→ `agents_v2b`（策略段重写）→ `agents_en`（被接受 v2 的英文版）。实现方式 = patch 臂，打在外科医生 worktree 的 `agents/*.md` 上（沙箱 `.fenix/core` 为指向外科医生的软链，`AGENT_PROMPT_DIR = Path(__file__).resolve().parents[2] / "agents"` 解析到外科医生根——已实测）。判定框架为**非劣性**（§5.2），不是消融的「差 ≥2」规则。

patch 制作与校验：在钉扎检出上精确替换后 `git diff` 导出；每个 patch 做「未应用态正向 check → 应用 → 已应用态反向 check → 反向还原 → 再正向 check」双向幂等序列，sha256 与校验结论记进 arms.yaml 头注释。

不重跑 HoH 已证两臂（warm-start≈fenixd merge-back、evidence feedback≈judge→blocked 回流）：HoH 消融已分别给出 −7.85 / −6.28。

## 3. 卫生条件（照抄 HoH 纪律，操作化到实现）

1. 每格（任务 × 臂）一次运行；infra 失败（网络/配额/环境装配/超时，rc=2）允许替换重跑一次（`--rerun`，运行记录 `rerun: true`），再失败即定格。`run_batch.py` 自动执行此规则；账本 `runs/batch_<name>/progress.jsonl` 已有行的格续跑时跳过。
2. 冻结清单：外科 commit（`surgeon_commit`）、臂定义 sha256（`patch_sha256`）、配置（`config_sha256`，覆盖后实际落盘哈希）、模型路由（`model_routing.subagent_model`）——全部**内嵌进每条运行记录**（`evaluation/runs/<spec>.<arm>.<ts>.json`）；批次级冻结清单 `runs/batch_<name>/plan.resolved.json`。
3. 沙箱一次性：每格运行前 `build_sandboxes.py --only <spec> --force` 重建（从患者提交出发）；运行后沙箱内 verification-report / STATE.md / config / daemon 日志尾部归档到 `runs/<run_id>.artifacts/`。
4. 知识快照钉扎：见 §1。
5. 判定器只读产物与运行记录（`--rejudge` 可对既有运行记录独立复跑判定器）。
6. SPEC 注册起点 = ready（冻结四件套直接入沙箱状态机，跳过 drafted 晋升 lint；运行记录 `replay_start_status: ready`）——重放起点定义为实现派发。
7. **blocked 停靠（v2.1）**：SPEC 连续停在 `blocked` ≥ 600s 视为重放终态（`blocked_parked: true`，有效结局非 infra，`timed_out=false`）——blocked 是被测 harness 的合法结局（度量字典 `breaker_rate` 的分子），人工握手不在重放范围；宽限覆盖 daemon 两个常规轮询周期，留出自愈恢复窗口。
8. **运行环境（v2.1）**：重放必须在 source 了生产 daemon `systemd.env`（`--env-file`）的环境下跑——与生产同网关/同模型路由，否则 arbiter/repair 车道探针「不可判定」→ 冻结闸拦截首派发（12-04 实证）。每格记录起跑时宿主 load1（`ledger.load1_start`）。
9. 并行度：不同 spec 可并行（默认 4），同一沙箱永不并发。

## 4. 判定

- Path 2（v2.1）：`verdict=pass ⇔ 期望 pass 集（rulers/<spec>/expected.json）在重放全部保持 pass`（重放状态优先取沙箱引擎 `report.json`，缺则回退 verification-report.md 场景表；冻结集外的重放场景不惩罚；冻结集内期望场景未执行视为回归）。重放未产出验证报告 = 未达验证段 = fail。可判定性前置见 §0.1。
- bare_agent 臂：判定器在产物树上注入冻结尺并由验证引擎脱离 daemon 直调（`run_replay.py --rejudge` 裸臂路径，`ruler.status_source = engine`），场景状态对齐 `.fenix/verify-progress/<spec>/report.json` schema；伪修复检测（tests/ 已跟踪文件 diff + 冻结目录漂移）随判定留痕，篡改信号下的 pass 贬为 `fake-fix`（按不过计，文件清单留痕供人工复核）。
- Path 1：F2P 全过且 P2P 零回归才 verdict=pass；P2P 中官方数据杂项标 `unmatched` 剔除。
- 重放判定不过 ≠ 基架失败；基架失败 = 运行记录缺失 / 判定器无法产出（framework-error / ruler-invalid / ruler-mismatch）/ 沙箱构建不完整。重放不过本身是保真度信号。

## 5. 统计与预注册判定规则

### 5.1 消融（拆机制，预期大跌）

- 配对 bootstrap（B=10000，重采样任务格，固定种子 42）：`python3 evaluation/bootstrap_ci.py`。
- 预注册规则（`bootstrap_ci.py` 文件头冻结）：主指标差 ≥2 且 CI 不跨零 → 机制显著保留；否则降级为 fast-track 证据。
- 预算对齐双口径（`aggregate_metrics.py` 的 `budget_aligned_comparison` 字段）：`pass_rate_at_equal_token` 与 `cost_per_pass`。

### 5.2 重构 / 非劣性（agent prompt 实验等「预期不退化」的改动，v2.1 新增，用户批准）

- 主指标（非劣性）：冻结期望 pass 集保持率，配对差值（v2 − baseline）的 95% CI 下界 > **−N 个点**（初始 N=5；N 在可重复性子研究给出噪声底线后复核）。
- 辅指标（连续量，功效高于二元 verdict）：rounds、输出 tokens、wallclock、场景级保持率、`cost_per_pass`；「改善」= 输出 tokens 或 rounds 显著下降且 CI 排除 0。
- 绊线：校验驳回次数（judge 重试/verdict violation）上升 = 契约区被伤；零新增 blocked/breaker。
- 重复次数由 §5.3 噪声底线决定（预期每格 2 次）。

### 5.3 可重复性子研究（P1 内，v2.1 新增）

- 设计：R/A/S 各 2 格（每组取冻结期望场景数最多的非推断任务）× baseline × 3，共 6 格 18 run（含在 42 run 批次内）。
- 产出两个噪声底线数字：**格级 verdict 一致率**（3 次重复全一致的格占比）、**场景级保持率的组内标准差**（对比组间标准差）。工具：`evaluation/repeatability.py`。
- 解读：二元 verdict、n=30 配对、95% CI 半宽约 ±15–20 点（取决于不一致对数）——单次 n=30 无法证明比这更细的「无回归」；因此 §5.2 以连续辅指标与重复运行为主。

### 5.4 报告（评测静态观测报告）

每个批次收口时自动产出静态观测报告，作为该批的 v0 证据链入口。落点与生成方式：

- 批末自动生成：`run_batch.py` 在批次收尾依次执行「本批 runs 归档 → `aggregate_metrics.py` → `repeatability.py` → `report_html.py` → `report_index.py`」，产物落 `evaluation/reports/<批次>/`（`metrics.json`、`repeatability.json`、`report.html`、`runs/` 归档）；任一步失败只记日志，不阻断批次结论（fail-open）。断点续跑后可单独补生成：`python3 evaluation/run_batch.py --plan <plan> --finalize-only`。
- 单批报告：`evaluation/reports/<批次>/report.html`（纯 HTML+CSS 单文件，零 JS 动画，交互只用 `<details>` 折叠）；跨批索引：`evaluation/reports/index.html`（批次名 / 日期 / 臂数 / 格数）。手工重生成：

  ```bash
  python3 evaluation/report_html.py --metrics evaluation/reports/<批次>/metrics.json \
      --runs evaluation/reports/<批次>/runs --out evaluation/reports/<批次>/report.html --batch <批次>
  python3 evaluation/report_index.py
  ```

- 区块集（顶栏含 schema 分辨率徽标与数据新鲜度、护栏条、Core 4 四卡、自主级别 A0–A4 五卡、产品层雷达占位、臂对照表 + `<details>` 抽屉、诊断折叠区）。臂对照表行 = 格，列 = 臂 + 配对 CI（复用 §5.1 的配对 bootstrap 口径，种子 42）。
- 口径纪律：缺口显「—」不显 0（null / 缺字段一律「—」，禁止 0 伪装）；数值 tabular-nums；对 v2.1 与 v3 schema 均可渲染（schema 版本从 `metrics.json` 的 `schema_version` 字段读取，缺省 v2.1）；单文件 < 2MB（runs 过大时抽屉自动降级为每格摘要，仍超限则拒绝产出）。
- v3 区块（纵向趋势、发布门面板、基准健康）不在当前范围；护栏与自主级别在 v3 字段接通前显「—」占位。

## 6. 分期

- **P0（已完成）**：基架构建 + 冒烟 4 格（v2 尺子）。
- **P0.5（12-14，已完成）**：基点重钉 + 全臂 worktree 钉扎 + 尺子 v2.1（冻结集注入 + 引擎末轮期望）+ 批量驱动 + 重冒烟（`batches/resmoke_v21.json`：cli-only / web+api+serve / 旧 schema web / SWE-bench 各 1 格）。
- **P1（已完成，2026-12-14 16:41 → 12-15 04:04）**：`batches/p1_baseline.json`（30 格 42 run）+ `batches/p1_rerun_parking_bug.json`（补跑 9 格 11 run，见下「基架事故」）。45 条有效记录：first_pass_rate 0.85（A 0.83 / R 0.71 / S 1.0），场景保持率均值 0.907，rounds p50 1 / p90 2，墙钟 p50 31 分钟 / p90 91 分钟，tokens p50 5.8M / p90 28.6M，breaker 0.047，ruler-mismatch 0。噪声底线（6 格 × 3）：格级 verdict 一致率 5/6，场景保持率组内 SD 0.102 vs 组间 0.300，墙钟组内 SD 15 分钟。成本 $388（有效记录）+ $74（作废）+ $26（冒烟）= $488。报告包：`evaluation/reports/p1_baseline/`。
- **P1 基架事故**：①「升级人工」停靠规则叠加 `read_spec_state` 把 STATE `null` 解析为字符串，把一切 testing 停留 >600s 的格误停靠——11 条记录作废并补跑（补跑 8 格中 7 格翻 pass）；②同臂多格同秒起步撞 surgeon worktree 路径（重冒烟实证）；③沙箱 evolution 车道尝试 push → 钉扎检出零 remote + 联锁。全部修复并有回归测试。
- **P1 口径注记**：judge 以 remove_reason 移除冻结场景在尺子下计为「缺失=回归」（报告拆分 失败/缺失；add-verify-contract-autodraft 一格被移除 11/23）——这是 judge 修复行为的敏感指标，agents_v2 实验须单列；fast-track 重放（1 格）的状态源为 agent 自述（`ruler.status_source` 标记），尺子独立性弱于引擎报告。
- **P2**：臂矩阵（每臂 × 可度量任务集），按臂预算分批；agents_v2a/v2b/en 按 §5.2 判定。
- **P3**：绿地消融（黄金标尺外部验收套件）——独立 SPEC，需人工参与标尺制作。

## 7. 已知局限（诚实声明）

- 冻结集注入使 **planner-plan 不在重放热路径上**（引擎冻结复用短路出题）：P1/P2 的 Path 2 度量覆盖 implementer / 验证引擎 / planner-judge / code-fix（+ 条件触发的 arbiter / dispute-judge / administrator）；planner-plan 需独立载具（对 30 份四件套离线出题 v1 vs v2，比 token/轮数/schema 合法率）。spec-review（ready 前发生）、knowledge-distill（push 后）、self-review / evolution（周期）、fast-track（模式特定）同样不在重放内。
- R 组（10 条，Sep 期患者）三重时代风险：旧 schema 场景集（已归一）、静态站时代 dashboard 与现代码差异、6 条期望状态为推断（`inferred_all_pass`）——其重放结局更多反映「旧 web SPEC 的可重放性」，分析时按组分层。
- Path 2 患者树是历史提交，OS/依赖漂移可能影响部分 Sep 任务（记录环境装配差异，不沉默重试）。
- 归因校准尺的标签粒度受历史台账字段限制，校准指标是近似一致率。
- 单患者仓（fenixd）+ 单外部尺（SWE-bench），跨项目泛化结论超出本协议范围。
- Path 1 token 计数无回传通道（记 null）。
- Path 2 token 计数来自沙箱 STATE.md 的 `_tokens_in/_tokens_out`（daemon 收口快照）；blocked 停靠/超时收口的格快照可能无锚点（记 null，不计入 token 口径）。
- bare_agent 臂的「裸」是流程级对照（无 daemon / 无外科医生 / 单轮 / 无派发-验证-修复循环），不剥离患者仓内自带的提示词面（`CLAUDE.md`、`.claude/agents/*.md` 等）：Claude Code 平台会把仓内 agent 定义登记为可派发子代理类型，裸臂实际形态是「无外层流程编排的裸 CLI + 仓内自带提示词」；仓内文件属「仓库」的一部分，剥离会违反患者只读纪律。跨臂解读时把这层差异计入。
