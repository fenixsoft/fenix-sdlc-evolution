# 验证报告：add-diagnostics-aggregation

> ⚠️ 本报告由框架于 2026-12-31T10:23:59Z 自动合成（裁决 Agent 未写报告，已由框架合成），内容为结构化验证产物（report.json / .fenix-run-result.json）的忠实渲染。
> 报告时效标记（判定本报告是否属上一轮）：合成源轮次指纹：report.json@2026-12-31T10:23:59.665149+00:00+run-result@mtime1798712639716090997

## 结论：✅ 通过（verified）

**状态：verified — 13/13 场景通过，0 失败，0 错误（全部场景通过）**

全绿快道: 13/13 场景通过、0 失败 0 警告——无分类对象，跳过 judge 机械 verified

| 指标 | 数量 |
| --- | --- |
| 通过 | 13 |
| 失败 | 0 |
| 错误 | 0 |
| 产品 Bug | 0 |
| 本链增量 Token（输入） | 3.75M |
| 本链增量 Token（输出） | 0.08M |


## 场景结果

| 场景 | 描述 | 状态 | 失败断言 | 分类 |
| --- | --- | --- | --- | --- |
| diag-stage-attribution-sum-eq-total | 阶段归因和等于总：fixture 三条运行记录（车道 implementer/verifier/admin，转录文件名前缀按 lane_from_session_name 词表 impl-*/verifier-*/admin-*，各自 tokens 与归档转录 assistant.message.usage 之和一致：1150/460/110，批总量 1720）聚合后 diagnostics.tokenomics_stage_attribution 在场，各阶段 token 之和等于记录 tokens.in+out 总和 1720 且阶段桶 ≥3（验收基准 specs/diagnostics-aggregation/spec.md:3-8「Σ stage_tokens = tokens.in+tokens.out」；输入面 design.md D4「归档到 <run>.artifacts/runs/」；tasks.md 1.1/1.3；转录 usage 字段路径与真实 .fenix/runs/impl-*.jsonl 同构） | pass | 0/5 | - |
| diag-stage-attribution-null-on-zero-usage | usage 缺失或全 0 输出 null：fixture 两条记录——r1 归档转录 assistant usage 全 0/0（真实转录常态）、r2 完全无归档转录——聚合后 tokenomics_stage_attribution 与 harness_tax 均为 null，不以 0 伪装（验收基准 design.md D4「usage 缺失或全 0 → harness_tax 与阶段归因输出 null」；tasks.md 1.2「缺输入为 null」；占位现状 evaluation/metrics_v3.py:608-618） | pass | 0/4 | - |
| diag-harness-tax-component-split | harness_tax 组件拆分：fixture 单记录转录含 3 次调用 usage 递增（in 1000/1600/2200）聚合后 harness_tax 在场，且含 system prompt / 工具定义 / 累积上下文三类组件键（键名宽松匹配 system\|prompt、tool、context\|ctx\|cumulative）、数值非负（验收基准 proposal.md「按调用的 system prompt / 工具定义 / 累积上下文 token 拆分」；design.md D4「组件成本按相邻调用差分近似」；tasks.md 1.1） | pass | 0/8 | - |
| diag-gate-hit-rate-declaration-lint | 门命中率·声明 lint 命中率：fixture mini-root（.fenix/admin_state_history.json 单 SPEC changes 10 次 ready 晋升 + 2 条 lint 拒绝标记条目 lint_rejected/declaration_lint_rejected（读侧冻结契约，字典口径分子源）+ 2 条声明 lint 拒绝 hook_audit 附记事件 + 2 条运行记录其一 daemon_final_status=blocked/blocked_parked，门事件文件另镜像进两条 <run>.artifacts/ 供归档读侧）以 --fenixd-root 显式传入聚合后 gate_hit_rates 在场且 declaration_lint.rate=0.2（2 拒绝 / 10 晋升）、blocked-env 门类有非空值（验收基准 spec.md:17-22「declaration_lint_hit_rate = 0.2」；design.md D4 门事件源三通道 + 度量字典 gate_hit_rates 行：分子 = changes lint 拒绝标记，hook_audit 为 hook 失败附记） | pass | 0/5 | - |
| diag-gate-hit-rate-null-no-events | 门事件缺席输出 null：fixture 仅 1 条最小记录（无 admin_state_history / hook_audit / 门类运行字段）聚合后 gate_hit_rates 为 null 或无任何非 null 数值率的结构，不以 0 伪装（验收基准 design.md D4「事件缺席的门类输出 null，不 0 伪装」；tasks.md 2.1「null 口径」） | pass | 0/3 | - |
| diag-oracle-strength-dist-three-classes | oracle 三档强度分布：fixture 冻结场景集 3 场景断言各 1（element_exists→弱 / text_contains→中 / json_path+expected→强；场景集按读侧唯一契约置 rulers 目录 /tmp/fx-diag-oracle/rulers/frozen-demo/test_scenarios.json（freeze_rulers 产物同构），另镜像 spec/changes/frozen-demo 与 <run>.artifacts/ 两处佐证封闭性缺省不自动探测）以 --rulers 显式传入聚合后 oracle_strength_dist 在场且 weak/medium/strong 三档计数相等且 ≥1（验收基准 spec.md:10-15「分布 weak=1 / medium=1 / strong=1」；分类规则 design.md D1 三档简化分类；CLI --rulers 帮助「不传则该字段 null」） | pass | 0/4 | - |
| diag-flaky-rate-and-noise-floor | flaky 率与噪声底线：fixture 4 条记录两格各 2 重复（alpha 两次 pass 一致；beta pass+fail 不一致；格级口径与 evaluation/repeatability.py cell_verdict_agreement 同源）聚合后 flaky_rate 键在场且值落在 (0,1] 区间（存在不一致格必为正）、noise_floor 非空（验收基准 design.md D3「接通 flaky_rate，新增 noise_floor」；tasks.md 1.1；口径出处 evaluation/repeatability.py:8-10 格级噪声底线） | pass | 0/5 | - |
| diag-null-discipline-bare-input | 裸输入 null 纪律：fixture 仅 1 条最小记录（无转录 / 无门事件 / 无重复 / 无冻结场景集）聚合后 diagnostics 六个接通键 tokenomics_stage_attribution / harness_tax / gate_hit_rates / flaky_rate / oracle_strength_dist / noise_floor 全部 null（gate_hit_rates 容忍全 null 结构），范围外四键 dora_four_keys / flow_five_metrics / mutation_kill_rate / coverage 保持 null，status 元数据键在位非空（验收基准 design.md D3 接通范围与 D2 null 纪律；tasks.md 2.1「null 口径」；占位现状 evaluation/metrics_v3.py:608-618） | pass | 0/13 | - |
| diag-archive-run-transcripts | run_batch 转录归档纯增量：直调 run_batch._archive_artifacts（现签名 (sandbox, spec, dest)，出处 evaluation/run_batch.py:141-165）对自造沙箱（.fenix/runs/ 两份 jsonl 各 50/3 行 + 既有归档候选）执行后 <run>.artifacts/runs/ 含两份转录、逐行合法 JSON、行数不超源文件（尾部语义）、预置 sentinel.jsonl 字节不变（纯增量）、既有候选 verification-report.md / STATE.md / fenixd.tail.log 仍归档（验收基准 tasks.md 1.3「增沙箱 run jsonl 转录归档…归档为纯增量，不影响既有产物消费方」） | pass | 0/7 | - |
| diag-aggregate-v21-contract-intact | 既有聚合契约不破坏：fixture 2 条有效记录聚合缺省输出仍含 v2.1 三段与正确计数（total_runs=2、baseline first_pass_rate=1.0），--schema v2 输出无 diagnostics 段、--schema v3 输出含 diagnostics 与 outcome_layer 段，空 runs 目录退出码 2 走既有容错语义（验收基准 tasks.md 1.2「接入 diagnostics 段」零破坏前提；退出码约定 evaluation/aggregate_metrics.py:50；schema 开关语义 evaluation/aggregate_metrics.py:392-395） | pass | 0/13 | - |
| diag-tests-diagnostics-green | tests/test_diagnostics.py 全绿：覆盖和等于总 / oracle 分类 / 命中率 / null 口径 / 转录在场与缺席两态（验收基准 tasks.md 2.1；交付物 tasks.md:12；契约钉住字段路径以防 run jsonl 格式随 CLI 版本漂移，见 design.md Risks） | pass | 0/3 | - |
| diag-tests-full-suite-green | 全套契约回归防线不破坏：python3 -m pytest tests/ 全绿，既有 evaluation 工具黑盒契约（aggregate_metrics 空目录/坏记录容错、repeatability、bootstrap 幂等等）不受 diagnostics 接入影响（验收基准 tasks.md 1.2/1.3 零破坏前提；套件形态 spec/knowledge/domains/ablation-evaluation/regression-suite.md） | pass | 0/2 | - |
| diag-dict-diagnostics-fields-registered | 度量字典登记诊断字段：docs/help/reference/metrics-dictionary.md 登记六个诊断字段的口径、来源与状态（tokenomics_stage_attribution / harness_tax / gate_hit_rates / flaky_rate / oracle_strength_dist / noise_floor），对齐 add-metrics-v3 的字典登记方式（验收基准 tasks.md 2.2；登记方式参照 add-metrics-v3 dict-v3-fields-registered；现状出处 docs/help/reference/metrics-dictionary.md:110-116 诊断层段仍为占位清单） | pass | 0/8 | - |

## 本轮场景集变更

当前稳定场景集共 13 个（第 1 轮）。

- 首轮写入 13 个场景

