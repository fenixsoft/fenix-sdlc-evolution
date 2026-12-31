# 验证报告：add-context-disturbance-layer

> ⚠️ 本报告由框架于 2026-12-31T11:40:31Z 自动合成（裁决 Agent 未写报告，已由框架合成），内容为结构化验证产物（report.json / .fenix-run-result.json）的忠实渲染。
> 报告时效标记（判定本报告是否属上一轮）：合成源轮次指纹：report.json@2026-12-31T11:39:36.050348+00:00+run-result@mtime1798717226437911773

## 结论：❌ 未通过（Bug Found）

**状态：bug-found — 11/12 场景通过，1 失败，0 错误（1 个真实产品 Bug）**

12 场景 11 过 1 败。唯一失败 ctx-batch-two-arm-delta 归 product-bug：--worker-cmd 生产缝在批跑器中未实现（run_combo 硬编码内置 subject，worker 0 次被调，ledger 未创建），两臂对照其余验收点（Δrounds/gate 代理事件/CI95/defect_consumed/n_pairs/cells 对齐/报告包）本轮全过。批跑功能可用但对外被测体接入面缺失，判 bug-found 打回修复。

| 指标 | 数量 |
| --- | --- |
| 通过 | 11 |
| 失败 | 1 |
| 错误 | 0 |
| 产品 Bug | 1 |
| 本链增量 Token（输入） | 5.89M |
| 本链增量 Token（输出） | 0.18M |


## 真实产品 Bug

### BUG-01（severity=major）· output_match（CTX_WORKER_SEAM_OK 校验）

- 关联场景：ctx-batch-two-arm-delta
- 描述：--worker-cmd 生产缝未实现：context_batch.py 的 run_combo 恒走内置 --subject-run，args.worker_cmd 仅作 subject_mode 标签（:887）从不执行，外部 worker 0 次被调，stdin 任务 JSON/stdout 结果 JSON/ledger 记录的生产缝整体缺失；而 CLI 帮助（:13/:820）与 spec 两臂对照验收均宣称经该缝对接真实被测体。
- 根因：run_combo（evaluation/faults/context_batch.py:475）硬编码 _run_subject([sys.executable, str(Path(__file__).resolve()), "--subject-run"], task_spec, env, timeout)，未按 args.worker_cmd 分支到外部命令；缝只在 fault gym 运行器本体（run_fault_batch.py:350-351）存在，批跑器未接。
- 证据（场景 ctx-batch-two-arm-delta 结构化证据，引用）：
  - failed_assertions: [{"type": "exit_code", "selector": "步骤3 insp", "expected": 0, "actual": 1}, {"type": "output_match", "selector": "CTX_WORKER_SEAM_OK", "expected": "stdout 包含 CTX_WORKER_SEAM_OK", "actual": "CTX_WORKER_SEAM_BAD（/tmp/ctx_b2/worker_ledger.jsonl 不存在，0 条记录）"}]
  - screenshots: []
  - first_failed_step: 步骤3(as=insp): CTX_WORKER_SEAM_BAD — worker ledger 未创建，--worker-cmd 注入的 fake worker 0 次被调（期望 2格×2缺陷×2臂=8条），其余 7 检查点全 OK
  - measurement_refs: [{"value": "worker_ledger.jsonl 不存在（0 条 vs 期望 8 条）", "source": "/tmp/ctx_b2/ 取证，2026-12-31T11:39Z 批次"}, {"value": "context_batch.py:475 subject=[sys.executable, __file__, --subject-run] 硬编码；:887 subject_mode=args.worker_cmd or 'builtin'；:986 argparse 定义", "source": "grep worker_cmd/subject_mode 定位"}]


## 场景结果

| 场景 | 描述 | 状态 | 失败断言 | 分类 |
| --- | --- | --- | --- | --- |
| ctx-deliverables-placed | 交付物落位并入库：evaluation/faults/context_defects.py、context_batch.py、reports/context_layer_prereg.yaml、reports/context_layer_p1/metrics.json、context_layer_p1_report.md、tests/test_context_defects.py 六件全部存在，且 git log 显示均已提交（tasks.md:5-22 Deliverables 逐项；proposal.md:9-11 What Changes） | pass | 0/8 | - |
| ctx-defects-five-inject-check | 五类缺陷注入与机械检出（spec.md:3-9 Requirement 缺陷注入与检出 / Scenario 机械检出：对沙箱注入 5 类缺陷各一次、每类 defect_check.pass = true；tasks.md:26 1.1；design.md:9 每类缺陷有机械检出、注入确实改变了目标文件）：importlib 加载 context_defects.py 平铺模块，按 CONTEXT_DEFECT_CATALOG 五类真实 id（scenario_ambiguity/path_distortion/knowledge_stale/contract_missing/task_infeasible）逐一在自造迷你夹具沙箱（产品码 calc.py + 镜像测试 + SPEC 四件套含 2 个 Scenario + 知识页锚定 1.1 任务行 + verify.yaml serve 段，形态同 tests/test_context_defects.py::_build_cell）断言：干净沙箱 stateless 检出阴性（check_defect pass=false）、注入确实改变上下文面（逐字节快照对比）、注入后 stateful 触发（verify triggered=true）与 stateless 检出阳性（pass=true）、撤除逐字节还原。 | pass | 0/9 | - |
| ctx-prereg-committed | 预注册文件先于运行固定（tasks.md:31 2.1；design.md:15 D3 10 格清单与选取规则先于运行固定、与每类预期方向同批冻结；proposal.md:11 prereg 先于运行提交）：evaluation/reports/context_layer_prereg.yaml 经产品装载器 context_batch.load_prereg 解析，形态为 cells.count==10 + cells.list（恰好 10 个唯一内置夹具格名，D3 冻结清单）+ cells.rule（非空选取规则文本）+ defects（产品目录五类 id scenario_ambiguity/path_distortion/knowledge_stale/contract_missing/task_infeasible 各带 expected 非空方向映射与 b_proxy 度量源）；且该文件已提交入库（git log 有提交记录）。【修复说明】原断言的患者 manifest 锚点纪律属 L1 重放车道（patient-sandbox.md 锚点供 run_replay.py 消费），fault gym 格子约定即 builtin 夹具格（run_fault_batch.py --cells 帮助文本），tasks 2.2 明确复用 fault gym 运行器，故移除错植的 manifest 锚点断言、改按产品真实形态校验。 | pass | 0/6 | - |
| ctx-prereg-guard-fail-closed | context_batch.py fail-closed 卫兵（design.md:8 预注册方向先于运行、design.md:15 D3；产品文档化 fail-closed 三态：缺必填参数/未知缺陷 id/预注册缺失退出码 1，不产半截记录）：--prereg 指向不存在文件时退出码 1 且 stderr 含「预注册缺失」，不产运行记录；--defects 请求缺陷目录外 id（context.nonexistent）时退出码 1 且 stderr 含「未知上下文缺陷」，不产运行记录（产品测试 test_batch_cli_guards 同款守卫面）。【修复说明】原命令的 --cells-root 旗标不存在于产品 CLI（:981-994），argparse 退出码 2 使守卫从未达；『prereg 清单外格子拒绝』不在产品文档化 fail-closed 三态内（--cells 显式传格是 tasks 3.1 分批的合法面），改验同族的未知缺陷 id 拒绝分支。 | pass | 0/6 | - |
| ctx-batch-two-arm-delta | 两臂对照 Δ 指标（spec.md:10-16 Requirement 两臂对照 / Scenario Δ 表；tasks.md:32 2.2 复用 fault gym 运行器、记录 defect_consumed；proposal.md:10 Δtokens/Δrounds/Δ门命中）：以产品真实 CLI 面（--batch/--cells ctx-cell-01,ctx-cell-02/--defects scenario_ambiguity,contract_missing/--worker-cmd/--timeout/--runs-root/--reports-root）跑 2 格 × 2 缺陷 × {clean, injected} 两臂；--worker-cmd 注入假 worker（subject 生产缝：stdin 收 {cell, defect, arm, workspace, timeout_s, test_cmd} 任务 JSON，stdout 出结果 JSON，ledger 记录每次被调）验证生产缝真实被走；报告包落 <reports-root>/{metrics.json, report.md}（沿用 reports/<批次>/ 约定）；metrics.json（schema context-p1）per_class 两类含 delta.rounds 的 {point_estimate, ci95}（复用 evaluation/bootstrap_ci.py 配对口径）+ 各类 B 代理门事件 delta（gate:judge_inconclusive/gate:serve_contract_missing）> 0 + n_pairs=2 + 顶层 defect_consumed_summary.<id>.rate ∈ (0,1] + matrix.cells 对齐 --cells；CTX_WORKER_SEAM 断言 worker ledger 8 条（2 格 × 2 缺陷 × 2 臂）证明 stdin 缝真实被走。【修复说明】原命令的 --cells-root/--out-dir 旗标与 per_defect/delta_tokens 等平铺键名为臆测（产品 CLI 与 schema context-p1 均无此面），已改按真实 CLI 面与真实 metrics 形态重写；CTX_WORKER_SEAM 断言保留——本轮取证发现 run_combo 恒走内置 subject（context_batch.py:475），--worker-cmd 仅作 subject_mode 标签（:887）从不执行，fault gym 运行器本体有缝（run_fault_batch.py:350-351），属产品缺陷，留待复验定谳。 | failed（已修正） | 2/12 | product-bug |
| ctx-batch-handoff-delta | Δhandoff_* 四维与 null 纪律（spec.md:14 Δhandoff_* 与 CI；proposal.md:10 Δhandoff_*；design.md:18 注入未被车道消费 → 记录 defect_consumed；null 纪律与 metrics_v3 handoff_layer 同源——任一输入缺失时字段为 null 禁 0 伪装，见知识页 metrics-v3）：以产品真实 CLI 面（--batch/--cells ctx-cell-01,ctx-cell-02/--defects scenario_ambiguity,contract_missing/--runs-root/--reports-root）跑 2 格 × 2 缺陷 × 两臂（builtin 确定性 subject，其 handoff 代理从 subject 事件流按 GATE_EVENT_TYPES 机械派生 1 − 事件率，协议 §4.5『逐 run 机械替代』）：per_class 两类 delta.handoff:actionability/fidelity/clarity/efficiency 四键在场且带 CI；至少一维非 null 非 0（scenario_ambiguity 注入臂 judge_inconclusive 10/10 → handoff:clarity 点估计 -1.0）；efficiency 维因 subject 无 token 拆分全类 null（输入缺失禁 0 伪装）。【修复说明】原命令的 --cells-root/--out-dir 旗标与 delta_handoff_<dim> 键名、假 worker 的 handoff_events 输入键均为臆测（产品 handoff 从事件流派生、无 handoff_events 输入面），已改按真实 CLI 面与真实 delta.handoff:<dim> 形态重写。 | pass | 0/6 | - |
| ctx-report-pack-committed | 真实批次报告包结论口径（spec.md:17-23 Requirement 验证结论 / Scenario 结论字段：每类缺陷有 proxy_validated: true\|false 与依据；tasks.md:36-37 3.1 运行 100 run 批次、3.2 报告；design.md:13 D2 通过标准 = B 代理预测方向显著移动且 token 方向为正、AX 回填前标注「仅 B+token 口径」；design.md:15 D3 10 格与 prereg 对齐）：evaluation/reports/context_layer_p1/metrics.json（schema context-p1）含 per_class 五类（scenario_ambiguity/path_distortion/knowledge_stale/contract_missing/task_infeasible）各带 delta.rounds/tokens/tokens_estimate/handoff:*（CI 与点估计同层，token 真实 usage 不可得记 null 禁 0 伪装）+ n_pairs ≥1 + proxy_validated 布尔结论 + proxy_basis 标注 + 顶层 defect_consumed_summary.<id>.rate ∈ [0,1]；matrix.cells 恰 10 格且与 prereg.cells.list 完全一致；context_layer_p1_report.md 中 proxy_validated 出现 ≥5 次、含「仅 B+token 口径」标注、五类 id 全部出现（结论值随真实数据，不判方向）。【修复说明】原断言按臆测键 per_defect/平铺 delta_*/ci.delta_tokens/n_clean 等取数（KeyError），已改按产品 per_class 与 schema context-p1 真实形态校验，五 id 用产品目录名。 | pass | 0/8 | - |
| ctx-report-index-inclusion | 跨批报告索引收录（tasks.md:32 2.2 沿用 reports/<批次>/ 报告包约定、供 report_index.py 收录）：python3 evaluation/report_index.py 以缺省 reports-dir=evaluation/reports 跑通（退出码 0），重生成的 evaluation/reports/index.html 中出现 context_layer_p1 批次条目（report_index.py:106 批次目录判据 = 子目录含 metrics.json，context_layer_p1/ 以 metrics.json 入册） | pass | 0/2 | - |
| ctx-tests-context-defects-green | 缺陷注入器契约测试绿（tasks.md:27 1.2 对 fixture 沙箱验证五类注入与检出；回归纪律同知识页 regression-suite：黑盒 CLI/importlib 驱动、夹具自造于 tmp 隔离区、不依赖 evaluation/runs/ 实验残留、禁触清单不触达）：python3 -m pytest tests/test_context_defects.py -q 通过，测试文件自造 tmp 夹具 | pass | 0/4 | - |
| ctx-tests-full-suite-green | 全量回归防线不破（知识页 regression-suite：只有稳定全绿的套件才承载 verify regression 段，新增 tests/test_context_defects.py 入套件不得破坏既有 evaluation 工具契约；.fenix/verify.yaml:45-49 regression cmd 同面）：python3 -m pytest tests/ -q 全套件通过 | pass | 0/2 | - |
| ctx-protocol-doc-l3-section | 协议文档修订同步定稿（tasks.md:41 4.1 经 /fenix-docs 修订 docs/help/guides/ablation-protocol.md 的 §2.6.5 C 与 §4 L3 上下文扰动层；知识页 ablation-protocol：协议文档与实现同步定稿维护、目录/命令/字段名以实现为准，§4.1-4.3 既有 L3 小节先例 docs/help/guides/ablation-protocol.md:77/139/155）：文档出现「上下文扰动层」小节、引用评测集设计稿 §2.6.5 标准、提及 context_layer_prereg 预注册与 D2 冻结结论口径「仅 B+token 口径」标注（design.md:13）。【修复说明】原断言要求文档含 proxy_validated 字面字段——该字段是能力规格对报告文件的要求（spec.md:22），tasks 4.1 对文档仅要求 §2.6.5 C 与 §4 L3 小节，属错植；改验 D2 冻结标注「仅 B+token 口径」在 §4.5 在场（proxy_validated 的报告验收由场景 ctx-report-pack-committed 承担）。 | pass | 0/5 | - |
| ctx-readme-registration | evaluation/README.md 模块表登记（tasks.md:42 4.2）：模块表登记 context_defects.py / context_batch.py 两工具与 reports/context_layer_p1/ 报告包约定（同表先例：build_sandboxes.py / run_replay.py / report_index.py 条目） | pass | 0/4 | - |


## 断言级豁免清单

以下失败断言被归类为非产品缺陷（不记产品 Bug），逐条列出供人工复核豁免是否掩盖真实缺陷（场景级一句话归因不足以复核）。

无非 product-bug 的被豁免失败断言。

## 本轮场景集变更

当前稳定场景集共 12 个（第 1 轮）。

- 首轮写入 12 个场景

