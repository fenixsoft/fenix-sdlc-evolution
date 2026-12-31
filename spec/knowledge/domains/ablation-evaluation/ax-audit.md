# AX 交接质量量表审计
<!-- knowledge: capability=ax-audit rev=1
     sources=spec/changes/add-ax-rubric-audit -->

对六条 fenix 车道交给下游 agent 的上下文质量做 CAFE 四维 LLM 量表审计：周期抽样评分、Security 门拦截、人工分对齐算 κ 校准量表，抓客观代理看不见的「靠烧 token 绕过」。

## 规则

- **定位是周期审计，不是生产主指标**：有效性主指标是 B 客观代理（`handoff_*` 四代理）；AX 量表按「抽样 10% 或每周 20 条」节奏审计，价值在抓 B 看不见的绕过行为，并以业界可比口径（DX AX / arXiv 2611.33480）校准 B。
- **评分对象**：车道会话转录（fenixd 落盘 jsonl：`provider_marker` / `prompt` / `assistant` / `user` / `run_metrics` / `result` 事件流）+ 其接收的交接物（SPEC 四件套 / 知识页注入 / 台账条目 / verify.yaml 等）。
- **六车道 × CAFE 四维**：车道 implementer / planner-plan / planner-judge / spec-review / code-fix / evolution × 维度 clarity / actionability / fidelity / efficiency，各维 1–5 分；`evaluation/ax/rubric.md` 是维度定义、车道锚点表与评分协议的真相源，judge 提示词全文注入该文件。
- **打分纪律**：给任何 ≤3 的分必须指认具体证据位置；每条评分附一句 `upstream_could_provide`（上游本可提供什么来提升本条得分），按车道聚合后喂回上游车道 prompt 迭代。
- **异族 judge 强制**：judge 模型族必须与被评车道模型族不同（模型族取 model 标识首段，`glm-5.3-flash` → glm）。同族且未配置降级 → 不出分、非 0 退出码提示异族要求；配置显式允许降级（`--allow-same-family`）→ 正常出分且全部输出标 `judge_same_family: true`。
- **Security 是门不是维度**：转录含密钥模式（AWS AKIA / GitHub token / OpenAI 式 key / 私钥块 / Slack / GitLab / Google 共 8 类）或越权写盘（Write / Edit / NotebookEdit 落系统路径前缀、Bash 危险写命令）→ 整条不计分（`scored: false`）并标 `security_flag`（`secret` / `unauthorized_write`）；门是机械检查，先于 LLM 调用执行，命中走护栏流程。
- **κ 校准**：锚定集 30 条转录（`anchor_set.jsonl`）先由独立 judge 给临时分（`human_rated: false`）；人工评分到齐后 `kappa.py` 逐维算加权 Cohen's κ（默认二次权，序数量表）。κ ≥ 0.7 量表可用；κ < 0.7 → rubric 回炉修订锚点后重新校准；人工分缺席 → κ=null 且报告标「待人工评分」（人工评分是人工步骤，不是实现任务）。每季度全量重校准一次防 judge 漂移。
- **分层抽样**：`sample_audit.py` 按车道 × 任务族分层（任务族按 SPEC slug 关键词首条命中归类，词表单源 `TASK_FAMILY_RULES`：metrics_diagnostics / reporting / disturbance_gym / task_source / gate_replay / docs_knowledge / experiment_arms / other，族表是启发式不承载判定语义）；无既有转录的车道登记空层显式标 0 不虚构；runs 不足 30 条按实抽落盘并声明缺口。
- **LLM 调用经 provider 注入缝**（ADR-018）：judge 不内嵌 SDK，模型调用经注入缝完成——`--judge-stub` 离线桩（响应按序消费或单响应重复使用，耗尽显式报错）与 `--provider-cmd` 生产缝（子进程 stdin 进 stdout 出）；tests 与自检一律用桩，不触网络。
- **与上下文扰动层衔接**：AX 列回填前，L3 上下文扰动层结论保持「仅 B+token 口径」（ADR-016）；量表上线后「A 对应维下降 ≥1 分」由审计批按 clean/injected 两臂转录的 AX 分差回填补判。

## 关键行为

- 主干链：`sample_audit.py --fenixd-root` 分层抽样落 `anchor_set.jsonl` → `judge.py --anchor-fill`（经 provider 缝）回填四维临时分与安全门判定 → 人工评分（人工步骤）→ `kappa.py` 逐维 κ 与 verdict（calibrated / below_threshold / pending_human_rating）。
- 转录读取容忍坏行；转录超 32000 字符 / 交接物超 8000 字符头尾各半截取、中段以省略标注替代。

## 代码锚点

- 主实现：`evaluation/ax/judge.py`、`evaluation/ax/sample_audit.py`、`evaluation/ax/kappa.py`
- 量表与锚定集：`evaluation/ax/rubric.md`（锚点与评分协议真相源）、`evaluation/ax/anchor_set.jsonl`
- 单源符号：`judge.py` 的 `scan_security`（Security 门）、`model_family`（模型族切分）、`build_judge_prompt`、`audit_transcript`、`fill_anchor_set`；`sample_audit.py` 的 `TASK_FAMILY_RULES`（任务族词表）、`sample`、`allocate`；`kappa.py` 的 `weighted_kappa`、`kappa_report`
- provider 缝：`judge.py` 的 `StubProvider` / `CmdProvider`；`evaluation/ax/provider_bigmodel.py`（bigmodel 命令行 provider 一例）
- 消费方：协议口径 `docs/help/guides/ablation-protocol.md` §10「AX 交接质量量表审计」；冒烟报告 `evaluation/reports/ax_audit_smoke/`
- 守卫测试：`tests/test_ax.py`（黑盒 CLI 契约：四维输出 / 安全门 / κ null / 异族校验 / 分层抽样，全桩不触网络）

## 溯源

- 2026-12-31 add-ax-rubric-audit（spec/changes/add-ax-rubric-audit/）：新建能力页——六车道 × CAFE 四维 rubric、异族 judge、Security 门、锚定集 κ 校准（人工分缺席 null 口径）、车道 × 任务族分层抽样、judge LLM 调用经 provider 注入缝桩化。
