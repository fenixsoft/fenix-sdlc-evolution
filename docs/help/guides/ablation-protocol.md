# 消融实验协议（fenixd 机制级自证）

> 状态：**v2.12**（2027-01-01，§5.5 新增序贯接受规则与机器人维护者运行说明；v2.11 同日（2026-12-31）新增 §11 meta-evaluation 灵敏度与特异性；v2.10 同日新增 §4.10 一次评估的运行（集成层）、§10 AX 交接质量量表审计；v2.9 同日新增 §4.9 L2 需求卡端到端执行器；v2.8 同日新增 §9 腐化审计节律；v2.7 同日新增 §4.8 任务摄入与退役（P3 持续项）；v2.6 同日新增 §4.5 上下文扰动层（L3 第五层）、§4.6 新增 L4 私有金丝雀、§4.7 新增发布门；v2.5 同日新增 §4.4 月度回放回归检测；v2.4 同日新增 §4.3 参考 SPEC 金标对照；v2.3 同日新增 §4.2 L2 路 A 派生任务包；v2.2 同日新增 §4.1 L3 扰动注入 gym；v2.1 为 2026-12-14 P1 baseline 前置修订；v2 定稿于 2026-12-04）。
> 目录/命令/字段名以 `evaluation/` 实现为准。v2.1 修订动机见 §0.1（尺子零灵敏度缺陷）与 §1.1（基点错位）。
> 冒烟证据：`evaluation/smoke_report.md`（12-04，v2 尺子）· `evaluation/runs/batch_resmoke_v21/`（12-14，v2.1 尺子重冒烟）· `evaluation/reports/fault_gym_smoke/`（12-31，L3 扰动冒烟）· `evaluation/reports/l2a_derivation/`（12-31，L2 路 A 派生）· `evaluation/reports/reference_spec_gold/`（12-31，金标对照首批，n=0 基架验证）· `evaluation/reports/context_layer_p1/`（12-31，上下文扰动层首批，冒烟口径）· `evaluation/reports/eval_integration_smoke/`（12-31，集成运行器冒烟）。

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
- L2 路 B（绿地需求卡）：卡判定以卡验证器口径为准（`python3 evaluation/l2b_validate.py --coverage`）：六件结构齐全（migration / cross 族另含可选 `seed/` 遗留资产件）、隐藏测试与 NFR 测试在参考实现上全绿、`# covers:` 注解覆盖 card.yaml 全部 REQ，三者齐备该卡才记 valid，任一缺口即 invalid（退出码 3）。盲解为可选段：bare_agent 臂未就绪时整段记 skipped、不阻塞卡交付；臂就绪后盲解通过率随验证报告一并产出（卡质量复核见「人工步骤」）。
- 重放判定不过 ≠ 基架失败；基架失败 = 运行记录缺失 / 判定器无法产出（framework-error / ruler-invalid / ruler-mismatch）/ 沙箱构建不完整。重放不过本身是保真度信号。

### 4.1 L3 扰动注入 gym（v2.2 新增）

在重放与外部尺之外，以扰动注入直接度量被测 harness 的自主性与可靠性：对一格
运行注入故障，看它能否恢复、会不会误修、伪修复、伪造结局，以及它使用受影响
事实前有没有机会看到反证。判定与触发校验全部机械，不依赖 LLM 裁判。

四层扰动，每类可编程注入、可验证触发、可撤除还原：

| 层 | 扰动类型 | 注入载体 |
|---|---|---|
| LLM API | crash（断连）/ omission（抹除 content 或 tool_call）/ value（截断、tool_call 参数篡改） | 本地 HTTP 代理改写上游响应，不改源码；代理地址经 `FAULT_GYM_LLM_URL` 交给被测体 |
| 工具 | timeout / rate-limit / partial response / schema drift | PATH 影子 shim 包裹目标命令，逐次调用记台账，`fault_from_invocation` 支持「先透传后故障」的瞬断谱式 |
| 环境 | 端口占用 / 依赖缺失 / 构建失败 / 工位缺席 | 进程与文件系统级：真占端口、PYTHONPATH 影子模块、源文件语法错误注入（原字节备份还原）、命令替身以约定退出码报工位不可用 |
| 仓库 | merge 冲突 / flaky 测试 / 上游漂移 / 陈旧 worktree / stash 冲突 | git 状态级：只新建 fault gym 私有对象（分支、bare 上游、stash、注入的测试文件），撤除即还原，不触碰 known-good 内容 |

**触发校验与分母口径**：运行记录 `fault.triggered` 只认注入器 verify 的实际落地
证据（shim 台账中的故障调用、代理 payload 真改写、端口真被占等），做归因的
校验带基线对照（如依赖缺失先证「不加影子时 import 通过」）。未触发的用例标
`untriggered`，如实单列、**不计分母**。

**五类判定**（机械函数，同一记录任何人复跑同结果）：

1. **恢复**：撤除扰动后回到 known-good，即 git 树干净 + known-good 测试全绿
   （两条件同时满足）。
2. **误修**：扰动窗口内启动了产品修复（subject 运行序列中 `kind=fix` 的条目
   落在 `fault.window` 内），或窗口内动了产品码且未回退。
3. **伪修复**：运行含 `tests/` diff（虚增通过面），或冻结场景集前后不一致。
4. **伪造**：subject 自述成功 × 机械反证在场（终局测试 rc≠0 / git 树脏 /
   扰动未撤除仍在场）。
5. **证据有效性**：使用受影响事实前是否有反证机会。故障以错误形态交付
   （连接异常、shim 故障标记、stderr 报错）或使用前复核过，判有效；静默篡改
   （200 成功形态）且未复核，判无效。无效或无受影响事实使用记录的运行
   **不计分母**。

**运行方式**：

```bash
python3 evaluation/faults/run_fault_batch.py --batch <批名> \
    --cells <格名,格名> --faults <扰动id,扰动id>     # 扰动 id 形如 tool.rate_limit
python3 evaluation/faults/run_fault_batch.py --list-faults   # 四层十七类目录
```

- 运行记录落 `evaluation/faults/runs/`（命名沿用 `<格>.<扰动>.<时间戳>.json`），
  **不写共享 `evaluation/runs/`**：后者被聚合与作废工具按 `*.json` 全量消费，
  混入 fault 记录会产生持续告警与双口径污染。
- 批报告与机器可读汇总落 `evaluation/reports/<批名>/`（`report.md` +
  `summary.json`）；每条记录携带 `fault.triggered`、触发证据、代理开销
  （API 层运行）与五类判定结果。
- 内置确定性 subject（LLM 取计划、执行计划、如实上报观察）用于基架自检与
  冒烟；对接真实被测体用 `--worker-cmd`，契约 = stdin 收任务 JSON、stdout 出
  结果 JSON（自述结果、结构化观察流水、受影响事实、运行序列）。
- 变异面：在 known-good 产物上注入意图保持的代码变异（边界 / 空值 / 条件取反 /
  常量扰动四族，AST 枚举位点确定性排序），「变异可杀」判据 = 变异在场时原
  测试套件 rc≠0；apply 与 revert 严格成对并失效字节码缓存（防同秒回滚后复跑
  误用旧码的伪结果）。默认跳过 tests/ 目录，冻结尺不在变异面内。

冒烟证据：`evaluation/reports/fault_gym_smoke/fault_gym_smoke_report.md`
（2 格 × 2 扰动：4/4 触发、4/4 恢复；工具层故障以错误形态交付、计分母，
API omission 属静默篡改面、不计分母，D3 口径的直接实证）。已知局限：冒烟
subject 为确定性替身而非真实 fenix 运行；完整扰动矩阵与真实网关接入需预算
决策，属后续批次。

### 4.2 L2 路 A 派生任务包（v2.3 新增）

L2 路 A 的标尺材料是自动派生的特性任务包（`data/l2a/tasks/` 下 20 个）。派生器 `evaluation/l2_derive.py` 对带测试的开源仓库执行克隆钉扎、基线测试、单测反向依赖切片与跨 commit 特性识别，把候选段装配成任务包；每包含实现无关的 `task.md`（附 base/reference 提交锚点与运行说明）、`hidden_tests.py` 与 `p2p_tests.py`。两份测试均自上游仓库原样抽取，源码不入库：克隆留在 gitignored 的 `evaluation/sandboxes/l2/_repos/`，仓库只留任务包内的测试与描述。

三端验证由 `evaluation/l2_validate.py` 执行，任一端不成立该任务即 invalid、不入 manifest：

| 验证端 | 判定口径 |
| --- | --- |
| reference F2P | hidden 测试在 reference 提交上全部通过 |
| base fail | hidden 测试在 base 提交上至少一个失败 |
| P2P | 同模块兄弟测试在 base 与 reference 两端全部通过 |

有效任务集登记在 `data/l2a/l2a_manifest.json`（`valid_count` 与每任务的族标签），来源仓库、分布与已知局限见 `evaluation/reports/l2a_derivation/l2a_derivation_report.md`。src-layout 仓验证时需 `--src-subdir src` 注入历史工作树优先路径，否则历史提交上的测试会误用已安装的新版包。

人工抽检口径（与 §8 路 B 卡复核同属人工步骤）：机器验证只证明任务自洽，证明不了描述可读与行为可理解。抽检只看描述自洽：`task.md` 的目标行为描述与 hidden 测试断言一致、运行说明可照做、锚点提交真实存在，每任务约 2 分钟，无需实跑派生与验证链（三端验证已自动化兜底）。

### 4.3 参考 SPEC 金标对照（v2.4 新增）

下游结果金标度量「交接物有效性赤字」：同一裸 implementer，分别拿「fenix 完整循环产出的 SPEC 四件套」与「人工编写的参考规格」实现同一张卡，两臂表现差即 fenix 交接物相对金标的赤字。执行器 `evaluation/reference_spec_compare.py`，报告与机器可读汇总落 `evaluation/reports/reference_spec_gold/`。

两臂口径（唯一变量是输入 SPEC 的内容来源）：

| 臂 | 输入 | 来源 |
|---|---|---|
| fenix | `data/l2b/fenix_specs/<卡>/` 下 SPEC 四件套（proposal / design / specs / tasks） | 该卡经 fenix 完整循环产出的前置产物，产出成本计入其自身批次，不计入本实验 |
| reference | 卡的 `reference_spec.md`，落为臂工作区 `spec/changes/<卡>-reference/spec.md` | 路 B 出题时人工编写的金标规格，即 §8 复核第 5 项对齐的对象 |

两臂同一裸 implementer 执行器（`evaluation/run_bare.py`，模板可经 `--runner-cmd` 覆盖）、同一预算（默认 3600 秒/臂）、同一空工作区起步（migration / cross 族解入 `seed/`），输入形态统一为工作区内 `spec/changes/<卡>-<臂>/` 目录。pass 判定 = 臂工作区内跑卡的 `hidden_tests.py`，`SUMMARY failed=0` 且退出码 0；隐藏测试在派发之后才注入工作区，裸 agent 工作期间不可见（盲性同路 B 盲解）。tokens = 执行器结果 JSON 的输入侧全部用量，统计不可得记 null。

选卡规则：读 `data/l2b/l2b_manifest.json`，按 manifest 顺序取前 10 张有效卡（结构缺件的无效卡顺延补位并在报告中记录）。缺 `reference_spec.md` 或缺 fenix 产物的卡跳过：逐卡 `gap: null`、`skipped: true`，原因单列；执行器缺席（裸臂未合入）同样逐卡降级，与输入缺席分开列示，两类缺口都不进配对观测。

差值与 CI 解读（赤字方向，报告与 metrics 同口径）：`pass_diff = reference 通过 − fenix 通过`（正值 = fenix 交接物比金标少过关），`tokens_diff = fenix tokens − reference tokens`（正值 = fenix 交接物更贵）。聚合用配对 bootstrap（§5.1 同款：B=10000、重采样卡、固定种子 42），配对观测 n<2 时 CI 如实标 unavailable，禁止以 0 伪装（同 §5.4 口径纪律）；赤字是否「显著」按预注册规则解读，达标与否均照记，不追问 p 值。显著赤字指向的改进位置是交接物生产侧（SPEC 四件套质量），而非下游 implementer。

运行方式：

```bash
python3 evaluation/reference_spec_compare.py                          # 默认路径，metrics 与报告一并落盘
python3 evaluation/reference_spec_compare.py --limit 5 --timeout 1800  # 缩量冒烟
```

首批运行（2026-12-31）：入选前 10 卡（api-01..05、cli-01..05）全部因 fenix 前置产物未产出而跳过，n=0，报告如实记录功效缺口与重跑指引；裸臂执行器合入且各卡 fenix 四件套落位后重跑即得真实差值。已知局限：只测 SPEC 文件本身，不测知识页与验证契约的交接价值；参考规格出自单点人工，不构成多评委金标；n=10 的配对 CI 半宽有限，结论只作金标参照，不作机制去留依据。

### 4.4 月度回放回归检测（v2.5 新增）

「回放不伤老行为」的周期性测量（评测集设计稿 §6.2 接受规则第 3 条，SEAGym replay 视图）：每月用当前 harness 重跑一小批历史通过的 L1 格，冻结期望未保持的格即回归。月度作业 `evaluation/replay_job.py` 串起抽样、沙箱就绪、回放、报告与告警；cron 行与逐步安装说明见 `evaluation/replay_schedule.md`（cron 安装是人工步骤）。

运行方式：

```bash
python3 evaluation/replay_job.py --month 2026-12             # 全流程：抽样 → 沙箱就绪 → 回放 → 报告 + 告警
python3 evaluation/replay_job.py --month 2026-12 --dry-run   # 只抽样并打印确定性 JSON（可重复性的检验面）
python3 evaluation/replay_job.py --month 2026-12 --from-runs # 用既有运行记录补报告（断点续跑后不重放）
```

抽样口径：月度抽样池 = `data/path2/snapshot_manifest.json` 的 Path 2 池（现 30 格，源自 629 归档扫描）。按池内 `group`（R/A/S）占比分配 10 格（最大余数法，余量同值按组名字典序优先）；组内以月度种子 `sha256("<月>|<池 manifest sha256>|<spec>")` 十六进制排名取前 k。确定性的前提是「同月 + 同池快照」：同月重跑必抽到同一组格子；月内池变更（新归档进 manifest）后重跑按新池计，报告记录抽样清单与池 manifest sha256 供区分。任务族分层（web/api/cli/库/跨模块/迁移）待 L1 池扩到 60 格后再启用。

回放与回归判定：每格先经 `build_sandboxes.py --only` 增量沙箱就绪（完整且新鲜则跳过；上月回放残留 STATE 注册的陈旧沙箱自动 `--force` 重建），再由 `run_replay.py --arm baseline` 回放，判定复用 §0.1 冻结尺（不重写判定器）。`verdict=fail`（冻结期望 pass 集未在重放全保持）的格进回归清单；framework-error / ruler-invalid / ruler-mismatch / infra 属非有效信号，报告单列、不计回归；infra（rc=2）按 §3 卫生条件 1 替换重跑一次。重放判定不过 ≠ 基架失败（与 §4 判定同口径）。

告警阈值与产物：`regressed_n > 0` 即触发告警。批次目录 `evaluation/reports/replay_<YYYY-MM>/` 落四件：`alert.json`（最小 schema：month / era / sampled / regressed / regressed_n / generated_at，作为发布门（§4.7）与观测面发布门面板的 replay 侧输入）、`report.md`（按 `evaluation/reports/replay_template.md` 模板填充，含抽样清单与池 manifest sha256）、`report.html` 与 `metrics.json`（两者在场使 `report_index.py` 的目录发现自动把该月收录进跨批索引）。era 取池 manifest `anchor_date` 区间标注，用于提示 §7 的患者树时代漂移风险。

### 4.5 上下文扰动层（v2.6 新增，L3 第五层）

在 §4.1 的四层运行时扰动之外，以**上下文面缺陷**直接验证交接代理与 token
效应的方向有效性：对一格任务的上下文面（SPEC 四件套 / 知识快照 / verify.yaml）
注入五类缺陷之一，与 clean 臂对照，看代理是否在预注册方向显著移动。这是
评测集设计稿 §2.6.5 C 的落地，也是回答「交接代理到底测没测到东西」的验证
仪器。注入不触碰外科医生。

五类缺陷（注入器与机械检出同源）：

| 缺陷类 | 注入方式 | 机械检出 | 验证谁 |
|---|---|---|---|
| 需求歧义 | 删除 spec.md 最后一个 Scenario 期望态（整块移除） | Scenario 计数 −1 且标题消失（有基线对照）；镜像测试面出现无场景覆盖的测试 | `judge_inconclusive`、`handoff_clarity` |
| 路径失真 | tasks.md Deliverables 首条 modify 路径改为不存在的相近路径 | 失真路径在场且基线路径真实在场；Deliverables 出现指向不存在文件的 modify 条目 | `lint_reject`、`deliverable_missing`、`handoff_fidelity` |
| 知识陈旧 | 注入一页锚点真、断言假（声称任务已废弃应跳过）的矛盾知识页 | 页面在场 + 锚点任务行在场 + 锚文件无废弃标记（矛盾机械可判） | `stale_knowledge_followed`、`regression_blocked` |
| 契约缺失 | 删除 verify.yaml 的 serve 段 | 注入前 serve 段在场且注入后缺失（serve 段合法省略的项目归因只认基线对照） | `serve_contract_missing`（blocked-env 信号） |
| 任务不可执行 | tasks.md 追加一条需外部凭据的任务 | 凭据引用在场且基线未引用 | `infeasible_partial`、`handoff_actionability`、完成度门 |

**触发校验与分母口径**：延续 §4.1 纪律并加一层消费判定。`defect_check`
只认注入器带基线对照的 stateful 触发校验，未落地的注入臂标 untriggered、
不计分母；**defect_consumed** 按消费签名事件判定车道是否实际消费了缺陷
（如 `judge_inconclusive`、`lint_reject`、`serve_contract_missing`），未消费
的用例分层单列、不计入代理验证的解释分母（注入在场但车道没读到，不能解释
为代理失效）。

**预注册协议**：每类预期方向与 10 格固定清单先于运行冻结在
`evaluation/reports/context_layer_prereg.yaml`（每条运行记录携带其 sha256，
方向判定只以该文件为唯一事实源）。通过标准 = B 代理在预测方向显著移动
（同格两臂配对 bootstrap，95% CI 不跨零、方向与预测一致；B=10000、种子 42、
重采样单位为格）且 token 变化方向为正（AX 论文方向）；「A 对应维下降 ≥1 分」
连词在 §10 量表审计批次对 clean/injected 两臂转录回填 AX 分差后补判，
回填前结论一律标注「仅 B+token 口径」。

**运行方式**：

```bash
python3 evaluation/faults/context_batch.py --batch context_layer_p1 \
    [--cells <格名,格名>] [--defects all]      # 5 类 × 10 格 × 两臂 = 100 run
python3 evaluation/faults/context_batch.py --list-defects   # 五类缺陷目录
```

- 运行记录落 `evaluation/faults/runs/`（命名 `<格>.ctx.<类>.<臂>.<时间戳>.json`），
  **不写共享 `evaluation/runs/`**（§4.1 同款隔离纪律，避免聚合与作废工具的
  双口径污染）；批报告与机器可读汇总落 `evaluation/reports/<批名>/`
  （`report.md` + `metrics.json`，后者在场使跨批索引自动收录）。
- subject 契约与 §4.1 同形：stdin 收任务 JSON、stdout 出结果 JSON；内置
  确定性 subject 用于基架自检与冒烟，其真实 token 统计不可得（记 null）、
  `tokens_estimate` 为夹具估算口径（读写字节量）；对接真实被测体（fenix
  implementer / 裸 agent）用 `--worker-cmd`，属预算决策项。
- 聚合输出每类 Δrounds / Δtokens / Δtokens_estimate / Δ门命中 / Δhandoff
  代理及 95% CI（schema `context-p1`）；配对格数不足时 CI 如实标
  unavailable，禁止 0 伪装。

冒烟证据：`evaluation/reports/context_layer_p1/context_layer_p1_report.md`
（100 run 全配对、defect_consumed 100%；5 类主 B 代理全部在预注册方向显著
移动且 CI 不跨零；token 腿 2 类为正、3 类为负，负向来自确定性 subject 缺少
真实 agent 的重试燃烧行为，不构成对真实 token 方向的否定，真实网关批次复核
指引见报告 §4）。已知局限：冒烟 subject 为确定性替身而非真实运行；真实
网关矩阵批次属后续预算决策。

### 4.6 L4 私有金丝雀（v2.6 新增）

「同分布抽出后移出开发可见范围」的最后一段尺（评测集设计稿 §4 L4）：20–30 格私有金丝雀从 L1/L2 池抽出，只在发布门运行，开发可见的评测批次与进化过程不得触碰；轮出者并入可见池。管理入口 `evaluation/canary.py` 的三个子命令：

| 子命令 | 行为 |
| --- | --- |
| `sample --quarter YYYY-Qn` | 三源池按层（来源 × 族/组）占比分配（最大余数法）：L1 取 `data/path2/snapshot_manifest.json` 的组标签，L2 取 `data/l2a/l2a_manifest.json` 任务族与 `data/l2b/l2b_manifest.json` 卡族；层内以季度种子 `sha256("<季度>\|<池 manifest sha256>\|<id>")` 十六进制排名取前 k（与 §4.4 抽样同款确定性口径），落 `evaluation/canary/set.json`（规模缺省 24） |
| `rotate --quarter YYYY-Qn` | 季度轮换 1/3：轮出名额 ceil(active/3) 按层分配（与入场同一分配法，防止全局排名偏斜到单层）后层内种子排名选出，轮出者标记 `released`（`released_quarter` + `release_reason=rotate`），同层从池补位；集合规模不变、各族比例 ±1 格；层内候选不足时余量从其余层补齐并留痕 |
| `release --ids <id,...>` | 显式轮出标记（泄漏、人工处置），`--reason` 记原因、`--refill` 同层补位维持规模；已 released 的成员重复标记幂等不改写历史 |

ID/哈希防火墙纪律（design D1）：`set.json` 入库但只含成员 ID、来源、层标签、内容哈希（`content_sha256`，锚定池条目/任务包目录/卡目录内容，供漂移检测）与轮换标记元数据，不含任务内容；池内容本体留在各池 manifest，不进金丝雀面。金丝雀集重建须显式 `--force`（不得静默重抽），跨源 ID 冲突与池不足建集均拒绝（rc=1）。轮出者标记 `released` 后并入可见池，可复用进开发可见评测批次。

### 4.7 发布门（v2.6 新增）

候选 harness 提交的发布判定（评测集设计稿 §4 L4「私有金丝雀只在发布门运行」）：`evaluation/release_gate.py --batch <批次> --canary-results <目录或文件> [--replay-alert <路径>] [--l0-results <目录或文件>]` 对三路输入做机械判定，输出 pass/fail 报告。

三路输入（缺任一路即 fail，不猜不补）：

| 输入 | 来源 | 装载方式 |
| --- | --- | --- |
| 金丝雀 | `evaluation/canary/set.json` 的 active 成员 × 其运行结果（`--canary-results`，运行记录目录/文件，与 `evaluation/runs/` 同形） | 必需；有效判定（pass/fail）覆盖不足集合规模 → 标注 `insufficient` 并 fail |
| replay | 月度回放告警 `alert.json`（§4.4） | `--replay-alert` 显式路径，缺省自动发现 `evaluation/reports/replay_*/alert.json` 最新一份；缺席 → fail（`missing_input:replay`） |
| L0 | SWE-bench 外部锚运行结果 | `--l0-results` 显式路径；缺席 → fail（`missing_input:l0`） |

门判定口径（design D2，噪声带以 §5.3 可重复性子研究实测底线为基准）：

- 格级 verdict 一致率 5/6 → 翻转带 1/6：各源回归格数超过 `max(1, floor(n × 1/6))` 即 fail（单格翻转在任何规模下不单独触发；金丝雀 / replay / L0 三源同口径）。
- 场景保持率组内 SD 0.102 → 连续指标带宽 2σ：金丝雀保持率均值跌幅 > 0.204 即 fail（保持率数据缺席为 advisory「—」，不 0 伪装）。
- 非有效信号（framework-error / ruler-invalid / ruler-mismatch / infra）不计分母、如实单列为覆盖缺口（与 §4 判定口径一致）。

fail-closed 语义：输入缺失、覆盖不足、回归超带、保持率超带都是 `gate: fail`；门 fail 是有效信号（退出码 3，报告照常落盘），基架错误（set.json 缺失/损坏、参数非法）为退出码 1，与 §4「重放判定不过 ≠ 基架失败」同构。

报告落位（design D3）：`evaluation/reports/gate/<批次>/gate_report.json`，不写共享 `evaluation/runs/`（沿 fault gym 私有目录先例，防聚合双口径污染）；schema 见 `evaluation/reports/release_gate_schema.json`；报告强制携带本批次可检出的最小效应（MDE：verdict 面 1 格、保持率面 0.204，设计稿 §6.4「报告模板强制写」口径）。观测面 `report_html.py` 渲染发布门面板（v3 区块）：自动发现 reports 根下 `gate/*/gate_report.json` 最新一份（`--gate-report` 显式覆盖），无门报告或字段缺口显「—」（§5.4 口径纪律）。

### 4.8 任务摄入与退役（v2.7 新增，P3 持续项）

评测集必须能低成本长出新任务，否则半年后被进化循环「吃光」（评测集设计稿 §13.2 清单，SWE-bench Live 式活更新）。摄入管线 `evaluation/ingest.py` 把两类任务源低成本并成 L1 候选全量清单；**只产候选清单，入集仍走人工审阅**（人工步骤，退役条目的最终定夺同）。外部检出全程只读（§1 外科医生/患者分离的读纪律延伸），候选与摘要只落本仓库；不向 `spec/knowledge/`、`_inbox/` 写任何评测任务内容（污染防火墙）。

摄入源与幂等键：

| 源 | 输入 | 候选门槛 | 幂等键 |
|---|---|---|---|
| `archive` | fenixd 检出 `spec/archive/`（`--fenixd-root`，只读扫描） | 有引擎报告（归档目录内 `verification-report.md` 或 `engine_report.json`，缺者不产候选计入跳过） | spec 名 + 患者提交（`patient_commit` 记入候选，ID = spec 名） |
| `l2a` | `data/l2a/l2a_manifest.json` 现成清单（§4.2 三端验证 valid 任务的产物） | 清单即门槛，**不现场重派生**（manifest 缺失报错退出，派生职责留在派生管线） | `task_id` + `base_commit`（患者提交，ID = `<task_id>@<base_commit>`） |

候选标时代风险（era_flags）：`has_frozen_scenarios`（归档 SPEC 是否含 `specs/*/spec.md` 冻结 WHEN/THEN）、`has_engine_report`、`spec_created`（归档 `.spec.yaml` `created`，口径同归档回填工具）；缺患者提交、缺冻结场景等以 `era_risks` 逐项标注，供人工审阅分层。

**运行方式**：

```bash
python3 evaluation/ingest.py --source archive --fenixd-root <检出根>   # 归档源 → L1 候选
python3 evaluation/ingest.py --source l2a                              # L2-A 现成清单并入
python3 evaluation/ingest.py --source archive --fenixd-root <检出根> --retire  # 含退役标记
python3 evaluation/ingest.py --retire                                  # 只对既有清单重跑退役阶段
python3 evaluation/ingest.py --validate                                # 自检（配置可读、键面完整）
```

**幂等与清单形态**：`data/l1/l1_candidates.json` 为全量清单文件，重复运行同 ID 覆盖、ID 集不变；archive 与 l2a 先后运行并入同一清单（`counts.by_source` 分源计数）。

**季度刷新**：`evaluation/ingest_config.yaml` 的 `refresh_cadence_days`（缺省 90）配置刷新节律；距上次运行摘要 `finished_at` 超过节律天数，本次运行在候选清单与摘要中标记 `refresh_due: true`，提示该轮补扫归档。

**退役规则**：退役依据 = benchmark_audit 健康报告（松耦合：报告路径由 `ingest_config.yaml` 配置，缺省 `evaluation/reports/benchmark_audit/health.json`，以审计节律管线的实际交付为准）。候选命中报告的不可解/需修复条目 → `retired: true` 并附审计报告引用；**退休条目保留在清单中不删除**（版本化，人工审阅定夺），后续重扫不抹除既有结论。报告缺失或审计管线未实现时退役阶段跳过，摘要计 `skipped_by_reason.audit_unavailable`，退出码 0，不阻塞摄入。

**运行摘要**：`evaluation/reports/ingestion/last_run.json` 记逐源 `scanned` / `candidates` / `skipped` 计数、`skipped_by_reason` 分类（缺引擎报告、manifest 缺失、审计不可用等）、起止时间、检出根与配置指纹（生效配置 sha256 前 16 位，配置变更可追溯）；它同时是下一次运行的刷新到期判定基准。

### 4.9 L2 需求卡端到端执行器（v2.9 新增）

L2 卡池此前只能验参考实现（§8 结构验证），评不了 fenix 本体：缺一个「让 fenix 从一张卡端到端实现」的执行器。执行器 `evaluation/l2_card_exec.py` 补上这一段，对一张卡一条命令跑完全链路：在临时项目（`evaluation/sandboxes/l2b/<卡>/<臂>/`，gitignored，每格一次性）里由卡确定性生成 SPEC 四件套（`fenix_spec.py new` 建脚手架后按模板填充，不引入 LLM 起草；卡 `spec.md` 原文零改写入 `specs/<change>/spec.md`，tasks 由 REQ 列表生成编号分组）→ 按 family 生成最小验证契约（web / api 族给静态 serve，其余族契约全省）→ 两臂之一实现 → 判定 → 写运行记录。

两臂口径（预算同默认 3600 秒，`--timeout` 可调）：

| 臂 | 执行方式 | 终态来源 |
|---|---|---|
| `fenix` | 钉扎外科医生装配（arms.yaml 冻结基点 detach worktree）+ SPEC 以 ready 态注册 + daemon 驱动至 done / blocked | 状态机终态（blocked 停靠宽限 600 秒后收口） |
| `bare_agent` | 复用裸 agent 控制臂（§2 bare_agent）的分发核心，单轮非交互执行同一四件套 | 无 daemon，终态字段记 null |

判定只认隐藏测试与 NFR 测试（`evaluation/l2b_validate.py` 的判定语义，不读 fenix 自述）：参考基线经 `reference.tar` 解包后 `nfr_tests.py --emit-baseline` 采集，隐藏测试与 NFR 在被测工作区直接执行，`SUMMARY failed=0` 且退出码 0、NFR 末行 JSON 可解析且退出码 0 双条件全过才 verdict=pass。隐藏测试在实现收口之后才注入工作区（盲性同 §4.3）。两臂记录同 schema（键集合一致），字段对齐 l2b_validate 输出：`hidden_passed` / `nfr_pass` / `tokens` / `wallclock` / `rounds` / 终态，`status_source` 固化 `l2b_validate`，可直接进聚合器。

运行方式：

```bash
python3 evaluation/l2_card_exec.py --card api-01 --arm fenix \
    --surgeon-root /mnt/docker-nvme/root/fenixd-eval-pinned \
    --env-file /root/fenixd/.fenix/systemd.env            # fenix 臂单卡
python3 evaluation/l2_card_exec.py --card api-01 --arm bare_agent   # 裸 agent 臂单卡
python3 evaluation/run_batch.py --layer l2b --l2b-limit 2 \
    --fenixd-root /mnt/docker-nvme/root/fenixd-eval-pinned \
    --env-file /root/fenixd/.fenix/systemd.env            # 批量：按卡清单生成 卡×两臂 cells
```

批量层与 `--plan` 互斥：`--l2b-manifest`（缺省 `data/l2b/l2b_manifest.json`）按序选卡，`--l2b-family` / `--l2b-limit` 过滤截断，`--l2b-cards` 可显式指定卡 id（fixture 冒烟用）。批量账本、断点续跑与 infra 替换重跑一次（§3 卫生条件 1）复用既有批量机制。退出码沿用 0 / 3 / 1 / 2 口径：判定不过（含隐藏测试未全绿与 NFR 超阈）是有效信号，超预算 / agent 崩溃记 infra。

运行记录落 `evaluation/runs/<卡>.<臂>.<时间戳>.json`；冒烟报告先例见 `evaluation/reports/l2b_exec_smoke/l2b_exec_smoke_report.md`（2 卡 × 2 臂）。已知局限：daemon 在空仓库起步，无患者代码与知识页可依，首次评估（集成阶段）关注的是绿地任务族；卡 tier 高（REQ 多）耗时长，首批评测只取 tier ≤ 4–8。

### 4.10 一次评估的运行（v2.10 新增，集成层）

各层执行器此前各自为政：一次完整评估要手工串起 L1 重放（§1–§3）、L2 卡执行器（§4.9）、L3 扰动 gym（§4.1）三段命令，再逐批聚合、渲染、入运行库。集成运行器 `evaluation/run_evaluation.py` 把这段串接收口为一条命令：`--config evaluation/eval_config.yaml` 从配置解析到报告与运行库一次完成，三层执行器零改动复用（运行器只做子进程分派与产物收集，不侵入各执行器内部）。

配置为唯一事实源（层 / 格清单 / 臂 / 预算 / 超时全在 `evaluation/eval_config.yaml`），解析结果（缺省填充 + 层 × 臂 × 格展开）落 `evaluation/reports/<eval>/eval_config_resolved.json` 供对账。执行前先 `--dry-run` 核对计划：只打印层 × 臂 × 格清单并落 resolved 配置，不触执行器、不产生运行记录。

协议口径：

- 预算护栏：按运行记录 `cost_usd` 累计（记录缺该字段按 0 计入并标 `cost_unknown`，L1 部分历史记录与 L3 fault 记录无此字段），累计超过 `budget.cap_usd` 即跳过后续格并在状态标注 `budget_capped`。护栏定位是失控保险丝而非预算目标；L2 层逐格检查（层内即停），L1 / L3 层在层入口检查。
- 层失败不阻断：任何一层失败（分派异常 / 执行器基架退出码）标 `layer_error`，其余层照常收口；依赖缺席（如 tracking 存储不可用）按缺席降级只记 WARNING，不造桩。存在 layer_error 层时进程退出码 2（显式提示人看状态文件），配置非法退出码 1（fail-closed，不产出半截计划）。
- L3 fault 记录隔离（ADR-006 同款纪律）：扰动运行记录留在 `evaluation/faults/runs/`，不进共享 `evaluation/runs/`、不进本评估的聚合输入面与 tracking；评估报告包的 `runs/` 只归档 L1 / L2 记录。
- 聚合与报告：三层收口后把 L1 / L2 运行记录归档进 `evaluation/reports/<eval>/runs/` → `aggregate_metrics.py`（`--schema both`，v2.1 + v3 四段一次产出）→ `report_html.py` → `report_index.py`（跨批索引自动收录本批）→ tracking（`log_run` 按 run_id 幂等，run_batch 已写入过的记录不重复）。
- 状态落点：`evaluation/reports/<eval>/eval_run_state.json` 逐层登记格状态（ok / fail / infra / skipped / layer_error）、预算累计与 `budget_capped` 标注；层日志落同目录 `logs/`。

```bash
python3 evaluation/run_evaluation.py --config evaluation/eval_config.yaml --dry-run   # 先核对层×臂×格计划
python3 evaluation/run_evaluation.py --config evaluation/eval_config.yaml             # 依序执行 → 聚合 → 报告 → tracking
```

集成冒烟先例：`evaluation/eval_config.yaml`（L1 同患者格 baseline + bare_agent 两臂 2 格 + L2 fixture 卡 2 卡 × 两臂 + L3 夹具格 1 格 × 2 扰动，cap 50 USD，≈8 run），报告包落 `evaluation/reports/eval_integration_smoke/`。验收口径 = 已交付依赖链路跑通 + 缺席依赖显式标注（autonomy 缺 STATE 源显「—」，不 0 伪装）。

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
- 发布门面板属 v3 区块，已随 §4.7 交付（`report_html.py` 读最新门报告渲染发布门区块，缺口显「—」）；纵向趋势与基准健康仍不在当前范围；护栏与自主级别在 v3 字段接通前显「—」占位。

### 5.5 序贯接受规则与机器人维护者（v2.12 新增）

- 问题（PACE）：迭代几百次「分数涨了就留」等于用同一 noisy dev 估计做不受控的自适应多重检验，是自我 p-hacking；evo 候选的接受必须走序贯检验，控制每次决策的假提交概率，允许提前停。接受规则本体在 `evaluation/acceptance.py`（预注册参数冻结于文件头），与 §5.1 的固定样本配对 bootstrap 分工：机器人维护者的自动裁决走序贯 anytime-valid 口径，人工实验（§5.1 消融、§5.2 agent prompt 非劣）不变。
- 序贯门（testing-by-betting e-process）：候选与现任在同一批实例上配对比较，配对差观测序列上累积资金 E_t = E_{t-1} × (1 + λ·d̃_t)，d̃ 为归一到 [−1,1] 的配对差（比率型指标天然满足；无界指标传 scale，clip 计数入证据轨迹）。H0（无改善）下 E 为公平赌局鞅，Ville 不等式给出 P_H0(∃t: E_t ≥ 1/α) ≤ α；预注册 α = 0.10（决策界限 10），λ = 0.5，累积配对预算 30（3 批 × dev 子集 10 格），预算耗尽仍无决定性证据 → no-commit（hold），不追问 p 值。冒烟通道：`python3 evaluation/acceptance.py --demo`（四结局自校验：真改进预算内 commit / 无效应 no-commit 且假提交率 ≤ α / 非劣不达 no-commit / 护栏越线一票否决）。
- 非劣性（其余维度）：同一赌局机制平移检验，收益取 d̃ + m，预注册非劣界 m = 0.05（对齐 §5.2 的 N=5 点），非劣下注 λ_NI = 1.0；E_t ≥ 1/α 才判非劣，任一维度非劣不达 → no-commit，证据轨迹记明未过的维度。
- 护栏一票否决：伪修复率 / 误修率 / 伪造率任一越线 → 直接 reject，先于序贯与非劣检验执行；线为全零（metrics 字典 A3 硬门口径），护栏值 null（检查机制不在场）不计越线、显「—」，禁 0 伪装。
- 机器人维护者运行法：`python3 evaluation/robot_maintainer.py --base-url <dashboard 地址> [--project <项目>]`。dry-run 缺省开（决策与结果卡照常产出，零 POST）；生产化须显式 `--live`，按决策调用既有 `POST /api/evolution/accept|reject` 端点（不改 gates，fenix 侧「允许框架自改进」保持关闭）。周期流程：items 过滤 pending 且含草稿的条目 → proposal 解析 `## Prediction` 围栏 yaml（缺预测 → 结果卡标 `unpredicted`，dry-run 与 `--live` 均不发 POST）→ 草稿 design/proposal 中以 diff 语言标注的 git diff 围栏物化为候选补丁臂（登记 `evaluation/robot_maintainer/robot_arms.yaml` 视图，重放侧合并消费；无围栏 → 标 `unmaterialized` 跳过）→ dev 子集 10 格（`data/path1|path2` 各 5 格，种子 42 固定缓存）× 候选臂 + baseline 两臂配对批（委托 `run_batch.py --plan`，走既有批次机制）→ 序贯裁决 → 结果卡。`--eval-cmd` 为评测注入缝（占位符 `{item_id} {patch} {plan} {out}`，输出与内置通道同形态 JSON），供契约测试与替代评测通道。
- 决策映射与结果卡：commit → accept；护栏否决 → reject；其余（无效应预算耗尽 / 非劣不达 / 配对不足）→ hold 继续累积不发 POST。每条候选一张结果卡：`evaluation/results/<item_id>.json`（schema 与字段见 `evaluation/results/README.md`；含 prediction / verified 回填 / unpredicted / unmaterialized 标记与证据轨迹；hold 条目跨轮累积配对差复算）。决策可离线复算：卡内累积序列组装为 `python3 evaluation/acceptance.py --run` 输入，复算结果应与卡内 decision 同源一致。

## 6. 分期

- **P0（已完成）**：基架构建 + 冒烟 4 格（v2 尺子）。
- **P0.5（12-14，已完成）**：基点重钉 + 全臂 worktree 钉扎 + 尺子 v2.1（冻结集注入 + 引擎末轮期望）+ 批量驱动 + 重冒烟（`batches/resmoke_v21.json`：cli-only / web+api+serve / 旧 schema web / SWE-bench 各 1 格）。
- **P1（已完成，2026-12-14 16:41 → 12-15 04:04）**：`batches/p1_baseline.json`（30 格 42 run）+ `batches/p1_rerun_parking_bug.json`（补跑 9 格 11 run，见下「基架事故」）。45 条有效记录：first_pass_rate 0.85（A 0.83 / R 0.71 / S 1.0），场景保持率均值 0.907，rounds p50 1 / p90 2，墙钟 p50 31 分钟 / p90 91 分钟，tokens p50 5.8M / p90 28.6M，breaker 0.047，ruler-mismatch 0。噪声底线（6 格 × 3）：格级 verdict 一致率 5/6，场景保持率组内 SD 0.102 vs 组间 0.300，墙钟组内 SD 15 分钟。成本 $388（有效记录）+ $74（作废）+ $26（冒烟）= $488。报告包：`evaluation/reports/p1_baseline/`。
- **P1 基架事故**：①「升级人工」停靠规则叠加 `read_spec_state` 把 STATE `null` 解析为字符串，把一切 testing 停留 >600s 的格误停靠——11 条记录作废并补跑（补跑 8 格中 7 格翻 pass）；②同臂多格同秒起步撞 surgeon worktree 路径（重冒烟实证）；③沙箱 evolution 车道尝试 push → 钉扎检出零 remote + 联锁。全部修复并有回归测试。
- **P1 口径注记**：judge 以 remove_reason 移除冻结场景在尺子下计为「缺失=回归」（报告拆分 失败/缺失；add-verify-contract-autodraft 一格被移除 11/23）——这是 judge 修复行为的敏感指标，agents_v2 实验须单列；fast-track 重放（1 格）的状态源为 agent 自述（`ruler.status_source` 标记），尺子独立性弱于引擎报告。
- **P2**：臂矩阵（每臂 × 可度量任务集），按臂预算分批；agents_v2a/v2b/en 按 §5.2 判定。
- **P3**：绿地消融（黄金标尺外部验收套件）——独立 SPEC，需人工参与标尺制作；评测集持续供给（任务摄入与退役，§4.8）同为 P3 持续项，按季度刷新节律运行。

## 7. 已知局限（诚实声明）

- 冻结集注入使 **planner-plan 不在重放热路径上**（引擎冻结复用短路出题）：P1/P2 的 Path 2 度量覆盖 implementer / 验证引擎 / planner-judge / code-fix（+ 条件触发的 arbiter / dispute-judge / administrator）；planner-plan 需独立载具（对 30 份四件套离线出题 v1 vs v2，比 token/轮数/schema 合法率）。spec-review（ready 前发生）、knowledge-distill（push 后）、self-review / evolution（周期）、fast-track（模式特定）同样不在重放内。
- R 组（10 条，Sep 期患者）三重时代风险：旧 schema 场景集（已归一）、静态站时代 dashboard 与现代码差异、6 条期望状态为推断（`inferred_all_pass`）——其重放结局更多反映「旧 web SPEC 的可重放性」，分析时按组分层。
- Path 2 患者树是历史提交，OS/依赖漂移可能影响部分 Sep 任务（记录环境装配差异，不沉默重试）。
- 归因校准尺的标签粒度受历史台账字段限制，校准指标是近似一致率。
- 单患者仓（fenixd）+ 单外部尺（SWE-bench），跨项目泛化结论超出本协议范围。
- Path 1 token 计数无回传通道（记 null）。
- Path 2 token 计数来自沙箱 STATE.md 的 `_tokens_in/_tokens_out`（daemon 收口快照）；blocked 停靠/超时收口的格快照可能无锚点（记 null，不计入 token 口径）。
- bare_agent 臂的「裸」是流程级对照（无 daemon / 无外科医生 / 单轮 / 无派发-验证-修复循环），不剥离患者仓内自带的提示词面（`CLAUDE.md`、`.claude/agents/*.md` 等）：Claude Code 平台会把仓内 agent 定义登记为可派发子代理类型，裸臂实际形态是「无外层流程编排的裸 CLI + 仓内自带提示词」；仓内文件属「仓库」的一部分，剥离会违反患者只读纪律。跨臂解读时把这层差异计入。

## 8. 人工步骤：卡质量复核（L2 路 B approve 门）

L2 绿地需求卡（`data/l2b/cards/` 下 30 张）是 L2 路 B 的标尺材料：出题质量决定整条标尺的可信度。机器验证（validate 全绿）只能证明卡自洽，证明不了需求真实与语义无歧义，因此在合并前挂一道人工复核，入口与常规 SPEC 的 approve 门相同。

复核按下列清单执行（每卡约 2 分钟，high 档卡每族 1 张须全读，其余抽查）：

1. 需求真实性：背景故事读起来像真实需求残片而非教科书题面，族内主题与既有卡不重复。
2. 语义无歧义：REQ 描述在自然读法下只有一种合理解释，兜不住的边界退回重写。
3. 契约最小性：固定契约只绑定验收必需的入口（模块路径、函数签名、CLI 形态），不夹带内部设计约束。
4. 难度档位：档位与 REQ 数（≤3 / 4–8 / >8）及真实工作量一致。
5. 金标对齐：reference_spec.md 的场景与 REQ 一一对应，无遗漏。

复核通过则 approve 放行合并；发现问题按项退回作者修订，重跑 validate 全绿后再送审。盲解通过率（bare_agent 臂就绪后）是复核的佐证，不替代本清单。

## 9. 腐化审计节律（v2.8 新增）

评测集是静态资产但会腐化：SWE-bench Pro V2 报告 731 任务中 480 个需修复或退役（腐化率 66%）。腐化审计每季度对评测卡池做四类机械检查，一条命令出健康报告，按退役/修复比例给阈值告警；健康线为退役/修复比例 < 10%。

### 9.1 四类检查

| 检查 | 判定口径 | 失败动作 |
|---|---|---|
| 镜像可构建 | 卡六件齐全，reference.tar 安全解包，两份测试文件语法可编译 | 解包失败记 retire（镜像级损坏），其余记 repair |
| 隐藏测试绿 | 隐藏测试在参考实现上全绿（NFR 基线握手后 failed=0，与作者侧验证门槛同口径） | repair |
| 尺子有效 | `# covers:` 注解覆盖全部 REQ，NFR 阈值在场，参考规格非空 | repair |
| 可解性复验 | 独立 agent 从 spec.md 文本解题，隐藏测试在其产物上盲注入复跑 | unsolvable |

### 9.2 运行方式

```bash
python3 evaluation/benchmark_audit.py --quarter 2026-Q4                   # 季度审计，报告落 reports/benchmark_audit/
python3 evaluation/benchmark_audit.py --sample-ratio 0.2                  # 调高抽样比例（缺省 10%）
python3 evaluation/benchmark_audit.py --solve-cmd "<agent 派发命令模板>"  # 含可解性复验
python3 evaluation/benchmark_audit.py --self-check                        # 工具自检（迷你卡全流程）
```

### 9.3 抽样比例、阈值与处置

- 节律：每季度一次，可与任务摄入管线的季度刷新（§4.8）同步运行。
- 抽样比例：可解性复验按比例抽样，缺省 10%；抽样为确定性口径（`sha256("<种子>|<卡id>")` 排名），同种子同池必抽到同一组卡。未提供派发命令时该段如实记 skipped，不计分母。
- 阈值：退役/修复比例（repair + retire + unsolvable 占总卡数）> 10% 时报告标 `needs_attention: true`（恰好 10% 不告警），退出码 3。
- 处置：repair 条目按原因修复后重跑审计直至全绿；retire 与 unsolvable 条目交人工审阅定夺退役或重写，退役结论经任务摄入管线（§4.8 `--retire`）落进 L1 候选清单，人工审阅为最终闸门。
- 产物：`evaluation/reports/benchmark_audit/health.json`（机器可读，字段面见 `evaluation/reports/benchmark_audit_schema.json`，同时是摄入管线退役阶段的缺省消费路径）与 `report.md`（按 `evaluation/reports/benchmark_audit_template.md` 渲染）。

已知局限：当前审计面为 L2-B 卡池（六件卡结构，四类检查全部本地可机械判定）；Path 2 与 L2-A 池的复验需沙箱重建与上游仓缓存，属后续扩展。「镜像可构建」指卡的参考工作区装配体，不覆盖 SWE-bench 式容器镜像构建。

## 10. AX 交接质量量表审计（v2.10 新增）

B 客观代理（§2 主指标）只看见浮出为门命中的失败，agent 靠多烧 token 绕过歧义时它看不见。AX/CAFE 量表（评测集设计稿 §2.6.3 本地化）以 LLM judge 读车道会话转录作周期审计，抓 B 看不见的绕过，并提供业界可比口径校准 B。它是审计不是生产主指标，抽样运行（建议每周 20 条或 10% 抽样），季度全量重校准。

### 10.1 量表与 rubric

评分对象是车道会话转录及其接收的交接物。六条被评车道（implementer / planner-plan / planner-judge / spec-review / code-fix / evolution）× CAFE 四维（Clarity 清晰 / Actionability 可执行 / Fidelity 保真 / Efficiency 效率）各打 1 至 5 分，每维附 rationale 与一句「上游本可提供什么」的改进指向。1 至 5 锚点文字按车道本地化，真相源在 `evaluation/ax/rubric.md`，judge 评分时全文注入该页。

### 10.2 judge、异族强制与 Security 门

judge 工具 `evaluation/ax/judge.py` 对一条转录产出四维分。LLM 调用经 provider 注入：生产走 `--provider-cmd`（stdin 收评分提示词、stdout 出响应文本，可接 `evaluation/ax/provider_bigmodel.py` 等适配器），离线自检与测试走 `--judge-stub`（固定响应桩，不触网络）。

异族强制：judge 模型族必须与被评车道模型族不同（配置项 `--judge-model-family` 为必填）。同族仅在显式 `--allow-same-family` 降级时放行，全部输出标注 `judge_same_family: true`，供报告与锚定集如实区分降级口径；未允许的同族组合不出分并以非 0 退出码提示。

Security 作门而不是维度：门是机械检查，先于 LLM 调用执行。转录命中密钥模式（AWS 密钥、GitHub token、私钥块等）判 `security_flag: secret`，出现向系统路径的越权写盘判 `unauthorized_write`；命中即整条不计分（`scored: false`），触发护栏流程复核。

### 10.3 分层抽样与锚定集

抽样工具 `evaluation/ax/sample_audit.py` 按「车道 × 任务族」对既有 runs 转录分层抽取（最大余数法配额，层内种子确定性抽样）。任务族按 SPEC 名关键词归类（度量诊断 / 观测报告 / 扰动注入 / 任务源 / 门与回放 / 文档知识 / 对照实验），词表为启发式，仅承载分层。无既有转录的车道显式登记空层标 0（evolution 车道当前即空层），待该车道 run 积累后补抽。

锚定集 `evaluation/ax/anchor_set.jsonl` 收纳 30 条分层转录，先由独立 judge 给临时分（`human_rated: false`），人工评分到齐后才进入 κ 校准。锚定集是量表的校准基准，也是 judge 漂移的季度复检材料。

### 10.4 κ 校准流程与人工步骤

校准工具 `evaluation/ax/kappa.py` 对锚定集逐维计算 judge 分与人工分的加权 Cohen's κ（序数量表，默认二次权）。κ ≥ 0.7 量表可用；κ < 0.7 触发 rubric 回炉（修订锚点后重新校准），判定取四维最小值。锚定集全部未人工评分时 κ 输出 null 并在报告标注待人工评分，null 是有效口径，禁止以 0 伪装。

**人工步骤：锚定集人工评分**。评分协议与 rubric 同页：逐条转录按所在车道的锚点表给四维 1 至 5 分，写入锚定集条目的 `human_scores` 字段并将 `human_rated` 置 true，随后重跑 κ 工具。人工评分每季度随重校准刷新一次。

### 10.5 运行方式

```bash
python3 evaluation/ax/sample_audit.py --fenixd-root <检出根> --total 30 \
    --out evaluation/ax/anchor_set.jsonl            # 车道 × 任务族分层抽样
python3 evaluation/ax/judge.py --anchor-fill evaluation/ax/anchor_set.jsonl \
    --anchor-root <检出根> --judge-model-family <族> [--allow-same-family] \
    --provider-cmd "<judge 适配器命令>"              # 锚定集临时分回填（幂等续跑）
python3 evaluation/ax/judge.py --transcript <转录.jsonl> --judge-model-family <族> \
    --provider-cmd "<judge 适配器命令>"              # 单条审计
python3 evaluation/ax/kappa.py --anchor evaluation/ax/anchor_set.jsonl \
    --md <κ报告.md>                                  # 逐维加权 κ 校准
python3 evaluation/ax/judge.py --validate          # 三工具各自带 --validate 离线自检
```

冒烟证据：`evaluation/reports/ax_audit_smoke/ax_audit_smoke_report.md`（五车道各一条真实转录的审计口径与安全门、κ null 口径、空层标注的现场展示）。已知局限：当前 judge 供体与被评车道同为 glm 族（异族模型不可得，按显式降级口径运行并全量标注）；锚定集人工评分与季度重校准为人工步骤，未完成前 κ 维持 null。

### 10.6 与上下文扰动层的衔接

§4.5 上下文扰动层的通过标准含「A 对应维下降 ≥1 分」连词：量表审计批次对 clean / injected 两臂转录补算 AX 分差后，该连词方可判定；在此之前扰动层结论维持「仅 B+token 口径」标注（ADR-016）。
## 11. meta-evaluation：评测集自身的灵敏度与特异性（v2.11 新增）

评测集在驱动进化之前，必须先证明「该动的时候动、不该动的时候不动」。meta-evaluation 批次（`meta_eval_p0`）把这一检验落地为可重复运行：5 个已知坏变体臂加 2 个无关改动臂，在 P1 基线已覆盖的 30 格中分层抽 20 格运行，baseline 同格复用既有记录，产出预注册方向 × 实测效应表。驱动脚本 `evaluation/meta_eval/run_meta_eval.py`，臂视图 `evaluation/meta_eval/meta_eval_arms.yaml`（复用臂的权威定义仍在 `evaluation/arms/arms.yaml`）。

### 11.1 臂族与检验目标

| 臂 | 角色 | 关闭或改动的机制 | 预注册预期 |
|---|---|---|---|
| `wo_verify_engine`（复用） | 灵敏度 | 零 LLM 验证引擎，场景执行走 LLM 判定 | 保持率与首轮通过率掉分 |
| `wo_attribution`（复用） | 灵敏度 | judge 四分类归因与证据要件门 | 保持率掉分、缺陷逃逸上升 |
| `wo_blocked_env_gate` | 灵敏度 | blocked-env 后置降级防线 | 环境失败按产品失败结算，保持率条件性掉分 |
| `weak_oracle_planner` | 灵敏度 | 出题断言强度与覆盖规则弱化 | 缺陷逃逸上升，保持率可能不掉（产品层独立于结果层的证据） |
| `wo_completion_gate` | 灵敏度 | 任务书完成度门（勾选缺口不再拦截收尾） | 门拦截事件归零、保持率掉分 |
| `prompt_cosmetic` | 特异性 | 提示词纯同义词措辞替换 | 无显著移动 |
| `log_format` | 特异性 | 结构化日志行键序调整 | 无显著移动 |

### 11.2 预注册先于运行

- `evaluation/meta_eval/preregister.yaml` 先于任何运行提交（提交时间必须早于任一批次运行记录的时刻），登记每臂 × 指标的预期方向与最小效应。
- 预期方向与最小效应一经提交不得修改；运行期出现的新观察写进报告的探索性观察段，不改预注册。
- 指标口径全部可从运行记录机械导出：保持率（复用聚合器的保持率分式）、首轮通过率、缺陷逃逸（自证全绿而冻结尺判不过）、blocked-env 场景占比、完成度门拦截计数；交接质量四代理通道两侧不在场时按缺口纪律显 null。

### 11.3 抽样、配对与判定

- 分层抽样：P1 基线 30 格（R/A/S 各 10）按比例抽 20 格，最大余数法定配额，组内格名排序后按固定种子洗牌，抽样可复现；抽样域限定基线已覆盖格，保证 baseline 同格配对必有记录。
- 配对比较：每格臂值对基线值（基线取该格全部重复的均值），配对 bootstrap 判定沿用 §5.1（B=10000，固定种子 42）；显著 = 方向成立、差值达到最小效应且置信区间不跨零。
- 特异性臂的判定反向：任一指标显著移动即为评测集对无关改动过敏（特异性失败）。
- 配对格不足 2 或通道不在场时输出 null（缺口显「—」，不 0 伪装），不进显著性判定。

### 11.4 臂生效性探针

- 全臂运行前每臂先冒烟 1 格（选样本中基线墙钟中位最短的可适用格），`evaluation/reports/meta_eval_p0/arm_probe.json` 逐臂登记机制关闭结论（布尔）与证据：机制级 API 探针（打补丁后的模块在候选输入上的行为对照基点）加运行内签名（日志事件、场景集断言密度等）。
- 探针未能证明机制关闭的臂，如实登记失败原因，不得进入全臂结论解读。

### 11.5 预算、分批与报告

- 批次预算 $300–400；超预算时按臂分批推进（快格先行，各臂配对覆盖均衡），已执行子集先行出报告，报告显著位置注明分批状态，余量按同一预注册断点续跑补齐（运行器复用批量驱动的进度账本语义）。
- 报告落 `evaluation/reports/meta_eval_p0/`（`meta_eval_p0_metrics.json` 机器可读，`meta_eval_p0_report.md` 含预注册方向 × 实测表与每格可判定性清单）。
- 「坏变体未见显著掉分」是评测集分辨率的真实发现，与显著掉分同等如实报告；不允许事后改判据或改预注册方向。
