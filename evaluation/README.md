# evaluation/ — 消融评测基架

> 由 SPEC `build-ablation-eval-harness` 构建并冒烟验证（4 格端到端，见 `smoke_report.md`）。
> 协议见 `docs/help/guides/ablation-protocol.md`，度量字典见 `docs/help/reference/metrics-dictionary.md`。

## 模块

| 文件 | 职责 |
|---|---|
| `run_evaluation.py` | 评测集集成运行器（一条命令串 L1/L2/L3 × 臂 → aggregate_metrics → report_html/report_index → tracking；预算护栏 cost_usd 累计超 cap 跳格标 budget_capped；层失败标 layer_error 不阻断；`eval_config.yaml` 为层/格/臂/预算唯一事实源，解析落 `reports/<eval>/eval_config_resolved.json`；SPEC add-evaluation-integration-runner） |
| `build_sandboxes.py` | 患者沙箱构建器（Path 2：snapshot_manifest → worktree@父提交 + 四件套 + 知识快照） |
| `run_replay.py` | 重放调度器（患者 × 消融臂 → 运行记录 + 冻结场景判定；`--rejudge` 判定器独立复跑，裸臂记录走注入+引擎直调分支） |
| `run_bare.py` | 裸 agent 控制臂执行器（bare_agent：患者沙箱内单轮非交互裸 coding agent，对照「无 fenix」） |
| `run_swebench.py` | SWE-bench Verified 执行器（Path 1：F2P/P2P 官方判定语义） |
| `tracking.py` | MLflow 实验运行库适配器（run 记录 → params=行为元组 / metrics=全指标展平点路径键；按 run_id 幂等、fail-open、进程内写串行化；SPEC add-eval-tracking-store） |
| `l2_derive.py` | L2 特性任务自动派生器（克隆钉扎 → 基线 → 单测反向切片 → 跨 commit 特性识别 → 任务包落 `data/l2a/tasks/<id>/`） |
| `l2_validate.py` | L2 任务三端自洽验证器（reference F2P / base fail / P2P 两端；invalid 不入 manifest，`--update-manifest` 重建） |
| `ingest.py` | 评测任务自动摄入管线（fenixd 归档 → L1 候选 + L2-A manifest 现成清单并入；幂等全量清单 `data/l1/l1_candidates.json`；benchmark_audit 报告驱动退役标记；季度刷新到期标记；摘要落 `reports/ingestion/`） |
| `benchmark_audit.py` | 基准腐化审计器（季度四类检查：可解性复验抽样 / 隐藏测试绿 / 镜像可构建 / 尺子有效 → 健康报告；退役/修复比例 > 10% 告警；报告落 `reports/benchmark_audit/`，退役标记经 `ingest.py --retire` 按同词表消费） |
| `reference_spec_compare.py` | 参考 SPEC 金标对照实验器（L2 卡 × {fenix 产出 SPEC, `reference_spec.md`} 两臂裸 implementer → 逐卡差值 + 配对 CI；缺参考/缺产物/执行器缺席的卡标 null 单列） |
| `faults/context_defects.py` | 上下文扰动层五类缺陷注入器（L3 第五层：需求歧义 / 路径失真 / 知识陈旧 / 契约缺失 / 任务不可执行；带基线对照的机械触发校验 + stateless 检出 + defect_consumed 消费签名） |
| `faults/context_batch.py` | 上下文扰动层批运行器（5 类 × 10 格 × {clean, injected} 两臂，复用 fault gym 运行器约定；聚合 Δrounds / Δtokens / Δ门命中 / Δhandoff 代理 + 配对 CI，逐方向对预注册比对） |
| `ax/rubric.md` | AX 交接质量量表 rubric 真相源（六车道 × CAFE 四维 1–5 锚点 + 评分协议：异族 judge / Security 门 / 抽样分层 / κ 校准；judge 评分时全文注入） |
| `ax/judge.py` | AX 审计 judge（rubric 引导 LLM 四维评分 + rationale + 「上游本可提供什么」；异族强制 `--judge-model-family` 同族须 `--allow-same-family` 显式降级；Security 门先于 LLM 调用；provider 注入缝 `--provider-cmd` / `--judge-stub`；`--anchor-fill` 锚定集回填幂等续跑） |
| `ax/provider_bigmodel.py` | bigmodel.cn judge provider 适配器（stdin=评分提示词、stdout=响应文本，anthropic 兼容协议；凭据经 `--config` 读 providers[] 或 `--api-key-env`，不落盘不打印） |
| `ax/kappa.py` | 锚定集加权 Cohen's κ 校准器（逐维二次权；κ<0.7 → rubric 回炉判定；缺人工分输出 null + 待人工评分提示，null 是有效口径） |
| `ax/sample_audit.py` | AX 审计分层抽样器（车道 × 任务族最大余数法配额、层内种子确定性抽样；无转录车道空层显式标 0；产 `ax/anchor_set.jsonl`） |
| `ax/anchor_set.jsonl` | 锚定集（30 条分层转录 + 独立 judge 临时分，`human_rated: false` 待人工评分；季度重校准的基准材料） |
| `canary.py` | L4 私有金丝雀集管理（分层抽样 / 季度轮换 1/3 / 轮出标记；`canary/set.json` 只含 ID 与哈希，D1 防火墙） |
| `release_gate.py` | 发布门（金丝雀 / replay / L0 三路结果 → 按噪声带判 pass/fail，fail-closed；门报告落 `reports/gate/<批次>/`，schema 见 `reports/release_gate_schema.json`） |
| `aggregate_metrics.py` | P0 度量聚合器（含 593 归档离线回填支持） |
| `bootstrap_ci.py` | 配对 bootstrap CI 与预注册判定规则 |
| `report_html.py` | 批次静态观测报告渲染器（纯 HTML+CSS 单文件；v2.1/v3 schema 容错；缺口显「—」；零 JS） |
| `report_index.py` | 跨批报告索引页生成器（`reports/index.html`：批次名 / 日期 / 臂数 / 格数） |
| `arms/` | 消融臂唯一事实源（arms.yaml + patch/cfg） |
| `smoke_report.md` | 冒烟验证报告（4 格端到端证据 + 基架缺陷修复清单） |

## 目录约定

- `sandboxes/` 与 `runs/` 运行时生成，不入 git。
  - `sandboxes/<spec>/`：Path 2 患者沙箱（worktree@患者提交，构建后只读）；
  - `sandboxes/swe/<instance_id>/`：Path 1 SWE-bench 沙箱（`--keep-sandbox` 保留供检视）；
  - `sandboxes/_surgeon/<arm>/<ts>/`：patch 臂的外科医生检出副本（git worktree + 臂补丁）；
  - `sandboxes/swe/_repos/`：上游仓裸仓缓存（partial clone，经本地代理）。
- `runs/<spec|instance>.<arm>.<ts>.json`：运行记录（判定唯一消费源）；
  `*.daemon.log`：沙箱 daemon 输出；`*.agent.log`：裸 agent 输出（bare_agent 臂，
  附 `*.claude-config/` 每 run 隔离配置目录）；`*.rejudge.json`：判定器复跑修正记录。
- `tracking.db`：MLflow 实验运行库（本地 sqlite，零网络依赖；run=格 ·
  params=行为元组 · metrics=全指标）。默认 URI 以仓库根为锚解析为绝对路径
  （`sqlite:///<仓库根>/evaluation/tracking.db`，不随进程 CWD 漂移），
  `run_batch.py --tracking-uri` 可改；`evaluation/tracking.db*` 不入 git。
  run_batch 每格运行记录落盘后自动写入（幂等：run_id 以 tag `eval_run_id`
  承载，重复 log 不产生第二条；fail-open：存储不可写只记 WARNING 不阻断批次）。
- `reports/<批次>/`：批次报告包（`report.html` 静态观测报告、`metrics.json`、
  `repeatability.json`、`runs/` 归档），批末报告链自动产出并入库；
  `reports/index.html`：跨批索引（批次 / 日期 / 臂数 / 格数）。
- `reports/<eval>/`：集成评估报告包（`run_evaluation.py` 产出：`eval_config_resolved.json`
  解析配置、`metrics.json` v3 聚合、`report.html`、`eval_run_state.json` 层/格
  状态与预算标注、`logs/` 层日志、`runs/` 归档；L3 fault 记录按 ADR-006
  隔离留在 `faults/runs/`，不进本包聚合面）。
- `reports/gate/<批次>/`：发布门报告（`gate_report.json`，schema 见 `reports/release_gate_schema.json`）；`canary/set.json`：金丝雀集（只含 ID 与哈希）。
- `reports/reference_spec_gold/`：金标对照批报告（`reference_spec_gold_metrics.json`
  机器可读汇总 + `reference_spec_gold_report.md` 中文报告；臂工作区落
  `runs/reference_spec_gold/`，运行时生成不入 git）。
- `reports/context_layer_prereg.yaml`：上下文扰动层预注册（每类预期方向 + 10 格
  固定清单，先于运行冻结；运行记录携带其 sha256，方向判定唯一事实源）。
- `reports/context_layer_p1/`：上下文扰动层批报告包（`metrics.json` schema
  `context-p1` 机器可读汇总、`report.md` 矩阵明细、`context_layer_p1_report.md`
  中文验证报告；`metrics.json` 在场使 `report_index.py` 跨批索引自动收录）。
  运行记录落 `faults/runs/`（`<格>.ctx.<类>.<臂>.<时间戳>.json`，与 L3 扰动
  gym 同款隔离纪律，不入 git）。
- `reports/benchmark_audit/`：基准腐化审计报告（`health.json` 机器可读，schema 见
  `reports/benchmark_audit_schema.json`，同时是 `ingest.py --retire` 退役阶段的
  缺省消费路径；`report.md` 按 `reports/benchmark_audit_template.md` 模板渲染）。
- `ax/`：AX 交接质量量表审计（协议见 `docs/help/guides/ablation-protocol.md` §10）：
  `rubric.md` 锚点真相源；`anchor_set.jsonl` 锚定集（人工评分与 κ 校准基准，
  judge 临时分经 `judge.py --anchor-fill` 回填）；审计报告落
  `reports/ax_audit_smoke/` 等批次目录。锚定集与 rubric 入库，judge 单条审计
  产物按批次落 reports，无新增运行时落盘目录。
- 种子数据在 `../data/path1/`（SWE-bench 池+30 选）、`../data/path2/`（归档扫描+30 选+快照锚点）与 `../data/l2a/`（L2 路 A 派生任务包）。
- `../data/l1/l1_candidates.json`：L1 候选全量清单（摄入管线输出，design：重复合并 ID 集不变）。顶层 `schema` / `updated_at` / `refresh_due` / `counts`（`total` + `by_source`）+ `candidates[]`：
  - archive 源候选：`id` = spec 名（幂等键 = spec 名 + 患者提交，`patient_commit` 记入候选）、`archived_date` / `spec_created` / `title` / `era_flags`（has_frozen_scenarios / has_engine_report / spec_created）/ `era_risks`；
  - l2a 源候选：`id` = `<task_id>@<base_commit>`、`task_package` / `hidden_test_path` / `p2p_test_path` 任务包引用；
  - `retired: true` 条目附 `retire_ref`（审计报告/条目/action 引用），保留在清单中不删除（人工审阅定夺）。
- `reports/ingestion/last_run.json`：最近一次摄入运行摘要（逐源 `scanned` / `candidates` / `skipped`、`skipped_by_reason` 分类、`started_at` / `finished_at` / `fenixd_root` / `config_fingerprint` / `refresh_due` / `retire` 段）；同时是下一次运行的刷新到期判定基准。
  - `../data/l2a/tasks/<id>/`：任务包三件（实现无关 `task.md` 内嵌 meta 锚点块、`hidden_tests.py`、`p2p_tests.py`，测试自上游原样抽取）；
  - `../data/l2a/l2a_manifest.json`：有效任务 manifest（`valid_count` + 族标签，仅三端验证 valid 任务入册）；
  - `../data/l2b/cards/`：L2 路 B 绿地需求卡（见 `docs/help/guides/ablation-protocol.md` §4/§8）。
- 派生报告：`reports/l2a_derivation/l2a_derivation_report.md`（来源仓库、分布、验证结果、人工抽检口径）。

## 用法

```bash
# 评测集集成运行器（L1/L2/L3 × 臂一条命令到报告；协议见 ablation-protocol.md §「一次评估的运行」）
python3 evaluation/run_evaluation.py --config evaluation/eval_config.yaml --dry-run  # 只打印层×臂×格计划
python3 evaluation/run_evaluation.py --config evaluation/eval_config.yaml            # 依序执行三层 → 聚合 → 报告 → tracking

# T1 患者沙箱（Path 2）：构建 / 校验 / 重建；摘要 JSON 落 stdout
python3 evaluation/build_sandboxes.py --group S --only <spec1>,<spec2>
python3 evaluation/build_sandboxes.py --group A          # 全组
python3 evaluation/build_sandboxes.py --group S --validate
python3 evaluation/build_sandboxes.py --group S --only <spec> --force

# T2 重放调度器（Path 2）
python3 evaluation/run_replay.py --list-arms
python3 evaluation/run_replay.py --check-arm wo_attribution --sandbox <spec>
python3 evaluation/run_replay.py --arm baseline --spec <spec> --timeout 3600
python3 evaluation/run_replay.py --rejudge runs/<run_id>.json   # 判定器独立复跑

# T2' 裸 agent 控制臂（bare_agent：无 fenix 对照；沙箱先 build_sandboxes 重建）
python3 evaluation/run_bare.py --spec <spec> --timeout 5400 [--agent claude|dsh] \
    --fenixd-root /mnt/docker-nvme/root/fenixd-eval-pinned
python3 evaluation/run_replay.py --rejudge runs/<spec>.bare_agent.<ts>.json  # 裸臂独立重判

# T3 SWE-bench 执行器（Path 1）
python3 evaluation/run_swebench.py --instance <instance_id> --timeout 3600 [--keep-sandbox]

# L2 路 A 任务派生与三端验证
python3 evaluation/l2_derive.py --repo <上游仓 URL> --out data/l2a/tasks \
    --manifest data/l2a/l2a_manifest.json --family library --limit 5
python3 evaluation/l2_validate.py --src-subdir src \
    --results evaluation/runs/l2a_final --update-manifest

# 评测任务摄入（L1 候选全量清单，幂等；协议见 ablation-protocol.md §4.6）
python3 evaluation/ingest.py --source archive --fenixd-root <检出根>     # 归档源 → L1 候选
python3 evaluation/ingest.py --source l2a                                # L2-A 现成清单并入
python3 evaluation/ingest.py --source archive --fenixd-root <检出根> --retire  # 含退役标记
python3 evaluation/ingest.py --retire                                    # 只重跑退役阶段
python3 evaluation/ingest.py --validate                                  # 自检

# 基准腐化审计（季度一条命令出健康报告；协议见 ablation-protocol.md §9）
python3 evaluation/benchmark_audit.py --quarter 2026-Q4                  # 四类检查，报告落 reports/benchmark_audit/（health.json + report.md）
python3 evaluation/benchmark_audit.py --sample-ratio 0.2 --solve-cmd "<agent 派发命令模板>"  # 调抽样比例 + 含可解性复验
python3 evaluation/benchmark_audit.py --self-check                       # 迷你卡全流程自检

# 参考 SPEC 金标对照（L2 路 B 10 卡 × 两臂裸 implementer；协议见 ablation-protocol.md §4.3）
python3 evaluation/reference_spec_compare.py                          # metrics + 报告落 reports/reference_spec_gold/
python3 evaluation/reference_spec_compare.py --limit 5 --timeout 1800  # 缩量冒烟

# 上下文扰动层（L3 第五层，5 类缺陷 × 10 格 × 两臂；协议见 ablation-protocol.md §4.5）
python3 evaluation/faults/context_batch.py --batch context_layer_p1    # 100 run 两臂批次 + 报告包
python3 evaluation/faults/context_batch.py --list-defects              # 五类缺陷目录
python3 evaluation/faults/context_batch.py --batch <批名> --worker-cmd "<cmd>"  # 对接真实被测体

# AX 交接质量量表审计（周期抽样审计；协议见 ablation-protocol.md §10）
python3 evaluation/ax/sample_audit.py --fenixd-root <检出根> --total 30 \
    --out evaluation/ax/anchor_set.jsonl --seed 42            # 车道 × 任务族分层抽样
python3 evaluation/ax/judge.py --anchor-fill evaluation/ax/anchor_set.jsonl \
    --anchor-root <检出根> --judge-model-family <族> [--allow-same-family] \
    --provider-cmd "python3 evaluation/ax/provider_bigmodel.py --config <config.yaml>"  # 临时分回填（幂等续跑）
python3 evaluation/ax/judge.py --transcript <转录.jsonl> --judge-model-family <族> \
    --provider-cmd "<judge 适配器命令>"                        # 单条审计（Security 门先于 LLM）
python3 evaluation/ax/kappa.py --anchor evaluation/ax/anchor_set.jsonl \
    --md evaluation/reports/ax_audit_smoke/kappa_report.md    # 逐维加权 κ（人工分到齐后）
python3 evaluation/ax/judge.py --validate                     # 三工具均带 --validate 离线自检

# T4 聚合与统计
python3 evaluation/aggregate_metrics.py --runs evaluation/runs --out evaluation/metrics.json
python3 evaluation/bootstrap_ci.py --demo
python3 evaluation/bootstrap_ci.py --a 1,0,1,1 --b 0,0,1,0

# L4 私有金丝雀与发布门（协议见 ablation-protocol.md §4.6/§4.7；设计稿 §4 L4）
python3 evaluation/canary.py sample --quarter 2026-Q4            # 从 L1/L2 池分层抽样建集（20–30 格）
python3 evaluation/canary.py rotate --quarter 2027-Q1            # 季度轮换 1/3：轮出者标 released + 同层补位
python3 evaluation/canary.py release --ids api-01,l2a-03 --reason leak  # 显式轮出标记（--refill 补位）
python3 evaluation/release_gate.py --batch gate-2027Q1-cand1 \
    --candidate agents_v2b --canary-results evaluation/runs/canary_q4     # 门报告落 reports/gate/<批次>/
python3 evaluation/release_gate.py --batch b --canary-results ... --replay-alert reports/replay_2026-12/alert.json --l0-results ...

# T5 静态观测报告（批末 run_batch 自动调用；也可手工重生成）
python3 evaluation/report_html.py --metrics evaluation/reports/<批次>/metrics.json \
    --runs evaluation/reports/<批次>/runs --out evaluation/reports/<批次>/report.html --batch <批次>
python3 evaluation/report_index.py
python3 evaluation/run_batch.py --plan evaluation/batches/<plan>.json --finalize-only  # 只补批末报告链

# 运行记录 → MLflow 实验运行库（run_batch 每格落盘后自动调用；
#   默认 sqlite:///<仓库根>/evaluation/tracking.db，--tracking-uri 改任意 MLflow 地址）
python3 evaluation/run_batch.py --plan evaluation/batches/<plan>.json \
    --tracking-uri sqlite:///tmp/tracking.db
```

## 依赖

评测链路此前仅 PyYAML；SPEC add-eval-tracking-store 引入唯一第三方重依赖
`mlflow`（实验运行库存储，跨批次比较用），一次性安装并固定版本：

```bash
pip3 install mlflow==3.18.2
```

- 固定 `mlflow==3.18.2`（tracking.py 适配器在其上验证；sqlite 后端即装即用）。
- mlflow 3.x 对本地 FileStore 后端默认进入 maintenance mode：tmp file store
  形态需显式 `MLFLOW_ALLOW_FILE_STORE=true` 启用（tests/test_tracking.py 按
  此设置；生产默认走 sqlite 后端，不受影响）。

## 退出码约定（run_replay / run_bare / run_swebench / release_gate / benchmark_audit）

- `0` 判定过 · `3` 判定不过（有效信号，非基架失败；bare 臂含 fake-fix 伪修复贬格） · `1` 基架错误 ·
  `2` infra 失败（协议允许替换重跑一次，重跑记录带 rerun 标记）。

## 回归测试（tests/）

`tests/` 提供黑盒 CLI 契约回归套件（pytest），锁定 evaluation/*.py 的公共
契约：`--validate` / `--demo` / `--list-arms` 自检模式、退出码约定、关键容错
语义（坏记录跳过 + stderr 警告、空 runs 目录报错）与幂等性（`--demo` 重复
运行输出一致）。

```bash
# 本地全跑（228 用例，约 40s）
python3 -m pytest tests/ -q

# 一键带回归报告（verify.yaml regression 契约同款命令）
python3 -m pytest tests/ -q --junit-xml=.fenix/regression/junit.xml
```

- 产物：`.fenix/regression/junit.xml`（JUnit XML，运行产物不入 git）。
- 与 verify 契约的关系：`.fenix/verify.yaml` regression 段引用上述一键命令
  （cmd + output 同路径 + format: junit），`python3 .fenix/bin/fenix_verify_contract.py`
  自证时实跑该命令并解析 JUnit XML；code-fix 车道 D5 门与周期回归检查点
  以该段为回归防线依据（段在场 + 自证通过即放行）。
- 新增用例的准入标准（SPEC add-evaluation-regression-suite design D1/D3）：
  1. **黑盒 CLI 契约**：subprocess 驱动 `evaluation/<tool>.py`，断言退出码 /
     stderr 关键词 / stdout 产物；不写白盒 import 级单测（不锁内部实现，
     抗重构）；
  2. **墙钟预算**：单用例 ≤10s，整套件 <60s；
  3. **禁触真实路径清单**：真实重放（`run_replay.py --arm …` 真跑）、
     SWE-bench 真实任务执行（`run_swebench.py --instance …` 真跑）、患者
     沙箱真实构建（`build_sandboxes.py` 非 validate 路径）、任何网络依赖
     ——一律不得进入用例；夹具样本自造于 pytest tmp，不依赖
     `evaluation/runs/`、`evaluation/sandboxes/` 实验残留。

## 消融臂表（arms/arms.yaml 为唯一事实源）

| 臂 | 机制关闭方式 | 类型 | 可度量任务集 |
|---|---|---|---|
| baseline | 无（对照组） | — | 全部 60 |
| wo_attribution | planner-judge 归因退化为二元 pass/fail、撤销证据要件门 | patch（core/verdict_check.py） | R/A 组 20 |
| wo_verify_engine | 场景执行强制走 LLM 判定路径（= use_new_verifier 强制 false） | patch（core/pm_engine/engine.py） | Path 2 全部 |
| wo_regression | `admin.regression.enabled=false` | cfg | 有下游触碰任务 |
| wo_distill | 归档蒸馏停用（approve_push 派发点摘除） | patch（core/pm_engine/engine.py） | knowledge_n>0 的 18 条 Path 2 |
| vanilla_fasttrack | 关闭并行出题（`verify.parallel_planning=false`）+ spec-review 车道（`gates.spec_review_mode=never`） | cfg | 全部 |
| bare_agent | **对照臂**（无 fenix）：daemon 全流程 + 外科医生车道 + 派发-实现-验证-修复循环全关，裸 coding agent 单轮非交互（默认 Claude Code `-p`，可切 DSH）只拿 SPEC 四件套与仓库 | external（`run_bare.py`） | 全部 Path 2 |
| agents_v2a | **非消融**（agent prompt 实验臂族）：17 个 `agents/*.md` 出处标签移出 + 模板内重复陈述删除，规则语义零改动（implementer.md 因字节快照锁保持 v1）；判定走非劣性框架 | patch（`agents/*.md`） | 全部 Path 2；门禁记录 `agent_prompt/v2a/GATES.md` |

- patch 臂在 fenixd 外科医生检出（`surgeon_base_commit` 钉扎）上制作，`git apply --check`
  与 `--reverse --check` 双向幂等校验通过（校验记录与 patch sha256 见 arms.yaml 头注释）；
  运行时补丁打在外科医生检出副本上，患者树与主树零接触。
- 沙箱卫生（非臂语义）：构建器统一关闭沙箱内 admin 周期任务；重放强制
  `gates.approve_mode=manual`（防自动 push 污染远程），覆盖后 config 的 sha256 记录进运行记录。

## 判定器

- Path 2：归档 `verification-report.md` 场景表为冻结尺（外在于消融臂），与重放产出报告
  场景名级 pass/fail 比对；冻结 pass 集在重放全部保持才 verdict=pass（冻结 fail 转 pass
  视为改善不惩罚）。判定器只读产物与运行记录，不读外科医生内部状态。
- bare_agent 臂：`--rejudge` 对裸臂记录在产物树上注入冻结尺（覆盖写 pristine）并由
  验证引擎脱离 daemon 直调执行冻结场景（`ruler.status_source = engine`），不读取裸
  agent 自述；伪修复检测纳入 tests/ 已跟踪文件 diff 与冻结目录漂移，篡改信号下的
  pass 贬为 `fake-fix`（按不过计）。
- Path 1：SWE-bench 官方判定语义——F2P 全过且 P2P 零回归才 verdict=pass；
  P2P 中官方数据杂项（如 `#15789`）标 `unmatched` 剔除不参与判定。

## v2.1（2026-12-14，P1 前置修订）

| 变更 | 落点 |
|---|---|
| 尺子 v2.1：冻结场景集注入沙箱（引擎冻结复用）+ 引擎末轮期望状态；旧 schema 归一；消费检查（ruler-mismatch） | `data/path2/freeze_rulers.py` → `data/path2/rulers/`；`build_sandboxes.seed_frozen_ruler`；`run_replay.judge` |
| 全臂 surgeon worktree 钉扎（baseline/cfg 不再因主树漂移拒跑）；独立钉扎检出 `/mnt/docker-nvme/root/fenixd-eval-pinned` | `run_replay.prepare_surgeon`；`arms/arms.yaml surgeon_base_commit=da737dd95` |
| blocked 连续 600s 视为终态（有效结局非 infra） | `run_replay.BLOCKED_PARK_GRACE_S` |
| 批量驱动：并发 / 断点续跑 / infra 重跑一次 / env 注入 / 产物归档 / 分支卫生 | `run_batch.py --plan evaluation/batches/<plan>.json --fenixd-root <钉扎检出> --env-file <生产 systemd.env> --parallel 4 --cleanup-branches` |
| 可重复性（噪声底线） | `repeatability.py --runs evaluation/runs --out <json>` |
| agent 提示词契约清单 + linter（重构实验前置） | `agent_prompt/contract_inventory.py` / `lint_agent_contracts.py`（见 `agent_prompt/README.md`） |

典型 P1 命令：

```bash
python3 evaluation/build_sandboxes.py --force --fenixd-root /mnt/docker-nvme/root/fenixd-eval-pinned
python3 evaluation/run_batch.py --plan evaluation/batches/p1_baseline.json \
    --fenixd-root /mnt/docker-nvme/root/fenixd-eval-pinned \
    --env-file /root/fenixd/.fenix/systemd.env --parallel 4 --cleanup-branches
python3 evaluation/aggregate_metrics.py --runs evaluation/runs --out evaluation/metrics.json
python3 evaluation/repeatability.py --runs evaluation/runs --out evaluation/runs/repeatability.json
```
