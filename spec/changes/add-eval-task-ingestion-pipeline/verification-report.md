# 验证报告：add-eval-task-ingestion-pipeline

> ⚠️ 本报告由框架于 2026-12-31T11:53:28Z 自动合成（裁决 Agent 未写报告，已由框架合成），内容为结构化验证产物（report.json / .fenix-run-result.json）的忠实渲染。
> 报告时效标记（判定本报告是否属上一轮）：合成源轮次指纹：report.json@2026-12-31T11:52:15.374555+00:00+run-result@mtime1798718002359532443

## 结论：❌ 未通过（Bug Found）

**状态：bug-found — 10/11 场景通过，1 失败，0 错误（1 个真实产品 Bug）**

11 场景：10 pass、1 fail，非 PASS 场景 1 个（ingest-deliverables-present）已逐断言归因（7 条断言全部 product-bug，同根因级联合并 1 个 Bug）。上轮 scenario-repaired 修复的 ingest-refresh-due-marker 本轮重跑通过，修复有效。ingest-deliverables-present 失败指纹与上轮一致：SPEC tasks.md:22 Deliverables 列名交付物 2026-02-01-sample-b/.spec.yaml 仍未落盘（实盘目录已不存在、实现侧 2026-03-01-sample-b 为空目录），判 product-bug 维持 bug-found 打回修复。无 flaky/env 归因。

| 指标 | 数量 |
| --- | --- |
| 通过 | 10 |
| 失败 | 1 |
| 错误 | 0 |
| 产品 Bug | 1 |
| 本链增量 Token（输入） | 4.88M |
| 本链增量 Token（输出） | 0.12M |


## 真实产品 Bug

### BUG-01（severity=major）· exit_code/output_match（交付物在场探针，7 条断言同根因合并）

- 关联场景：ingest-deliverables-present
- 描述：SPEC Deliverables 列名交付物 tests/fixtures/ingest_archive/2026-02-01-sample-b/.spec.yaml 未落盘：tasks.md:22 在列，git 全历史无此文件，实盘 2026-02-01-sample-b/ 目录不存在；实现侧只建了 2026-03-01-sample-b/（本轮核验该目录为空，上轮曾有 .spec.yaml 等三件），与 tasks.md Deliverables 列名不符
- 根因：实现侧 fixture 日期口径与 SPEC Deliverables 不一致（2026-03-01 vs 2026-02-01）且 sample-b 夹具内容缺失，tasks.md 1.1-2.3 勾选 [x] 但该交付物从未按列名创建
- 证据（场景 ingest-deliverables-present 结构化证据，引用）：
  - failed_assertions: [{"type": "exit_code", "selector": "交付物在场探针", "expected": "0", "actual": "1（探针 line20 交付物断言中止）"}, {"type": "output_match", "selector": "FILES-OK", "expected": "stdout 含 FILES-OK", "actual": "未出现，探针中止于 line20"}, {"type": "output_match", "selector": "CONFIG-OK", "expected": "stdout 含 CONFIG-OK", "actual": "未出现，探针中止于 line20"}, {"type": "output_match", "selector": "AUDIT-KEY-OK", "expected": "stdout 含 AUDIT-KEY-OK", "actual": "未出现，探针中止于 line20"}, {"type": "output_match", "selector": "README-OK", "expected": "stdout 含 README-OK", "actual": "未出现，探针中止于 line20"}, {"type": "output_match", "selector": "DOCS-OK", "expected": "stdout 含 DOCS-OK", "actual": "未出现，探针中止于 line20"}, {"type": "output_match", "selector": "P-DELIVERABLES-OK", "expected": "stdout 含 P-DELIVERABLES-OK", "actual": "未出现，探针中止于 line20"}]
  - screenshots: []
  - first_failed_step: 步骤1 run 探针 line20 assert：DELIVERABLE-MISSING ['tests/fixtures/ingest_archive/2026-02-01-sample-b/.spec.yaml']，退出码 1
  - control_samples: 同窗对照：ingest-archive-fixture-scan/ingest-archive-scratch-gradients 同批（batch1 并行2）pass，证明非负载互扰；缺文件为确定性状态。
  - spec_reference: spec/changes/add-eval-task-ingestion-pipeline/tasks.md:22 Deliverables 列 path: tests/fixtures/ingest_archive/2026-02-01-sample-b/.spec.yaml
  - git_evidence: git 全历史无 2026-02-01-sample-b/* 提交；实盘 2026-02-01-sample-b/ 目录不存在，实现侧 2026-03-01-sample-b/ 存在且为空


## 场景结果

| 场景 | 描述 | 状态 | 失败断言 | 分类 |
| --- | --- | --- | --- | --- |
| ingest-deliverables-present | 交付物落盘与登记检查：tasks.md Deliverables 全清单在场（evaluation/ingest.py、ingest_config.yaml、reports/ingestion/last_run.json、data/l1/l1_candidates.json、tests/test_ingest.py、ingest_archive 两夹具目录、ingest_l2a fixture manifest）；ingest_config.yaml 含 refresh_cadence_days 季度刷新配置与 benchmark_audit 报告路径配置；evaluation/README.md 模块表登记 ingest.py（任务 2.3）；docs/help/guides/ablation-protocol.md 新增「任务摄入与退役」小节（任务 2.2）。出处 spec/changes/add-eval-task-ingestion-pipeline/tasks.md Deliverables、design.md D2 | failed（已修正） | 7/7 | product-bug |
| ingest-archive-fixture-scan | 归档扫描主链路（R1+R6 冻结数字）：ingest.py --source archive --fenixd-root <fixture 归档>（3 条、1 条缺引擎报告）运行，摘要该源 scanned=3/candidates=2/skipped=1，skipped_by_reason.missing_engine_report=1；候选含 spec 名 sample-a（D7：archive 源 ID=spec 名）；每条候选含 era_flags 三键 has_frozen_scenarios/has_engine_report/spec_created（D3 最小集，spec_created 口径同 evaluation/backfill_archive.py 的 .spec.yaml 行解析）；运行摘要含 started_at/finished_at/fenixd_root/config_fingerprint（D8 字段完备）。夹具形态按字面 --fenixd-root 优先，<root>/spec/archive 组装形态兜底（扫描布局同 backfill_archive.py）。出处 specs/task-ingestion/spec.md「归档扫描/候选产出」「运行摘要/摘要字段完备」、design.md D3/D7/D8 | pass | 0/6 | - |
| ingest-archive-scratch-gradients | 归档扫描语义梯度（R1+D3 区分度）：临时 fenixd 根造 4 条归档——alpha 全齐（候选，双 flag true）、beta 缺 specs/*/spec.md 冻结场景（仍产候选但 has_frozen_scenarios=false：缺冻结场景只标时代风险不跳过）、gamma 缺 engine_report.json（不产候选，missing_engine_report=1）、delta-no-date 无日期前缀目录（候选 ID=目录名即 spec 名）；逐条校验 era_flags 布尔区分与 spec_created 取 .spec.yaml created。出处 specs/task-ingestion/spec.md「候选产出」、design.md D3/D7 | pass | 0/6 | - |
| ingest-archive-idempotent-rerun | 幂等（R2+D7）：同 fixture 归档源连续运行两次，archive 候选 ID 集与全量清单 ID 集两次完全一致、条数不变——重复运行重写后 ID 集不变。出处 specs/task-ingestion/spec.md「幂等」、design.md D7 | pass | 0/4 | - |
| ingest-l2a-source-candidates | L2-A 派生源（R3+D4）：ingest.py --source l2a 只读在库 data/l2a/l2a_manifest.json 现成清单（20 条 valid 任务）产出候选，候选 task_id 集合与 manifest 逐条 1:1；每条 base_commit 与 manifest 一致（幂等键 task_id+base_commit）；每条含任务包引用（data/l2a/tasks/<包目录> 且目录真实存在）；运行前后 data/l2a/tasks/ 目录集合不变（不现场重派生、不写任务包，派生职责留在 07 号 SPEC）。出处 specs/task-ingestion/spec.md「L2-A 派生源/L2-A 候选产出」、design.md D4、知识页 l2-derivation（manifest 仅含 valid 任务、任务包落 data/l2a/tasks/） | pass | 0/6 | - |
| ingest-l2a-manifest-missing-fails | manifest 缺失报错退出（D4 负向路径）：临时移走 data/l2a/l2a_manifest.json 后运行 --source l2a，须非零退出且带报错输出（不现场重派生兜底）；finally 恢复现场并断言 manifest 已还原。出处 design.md D4「manifest 缺失时报错退出」、知识页 regression-suite 退出码约定 | pass | 0/4 | - |
| ingest-retire-with-audit-report | 退役标记（R4a+D5）：先跑 archive 源确立候选，向 design D2 缺省审计路径 evaluation/reports/benchmark_audit/health.json 写入判 sample-a 不可解（action=retire）的健康报告，再运行 ingest.py --retire：sample-a 候选标 retired:true 且附审计报告引用（含 benchmark_audit），条目保留在清单中不删除（D5 版本化）。报告条目以 spec/task_id/id + action/verdict/disposition 多键别名自描述（add-benchmark-audit-cadence 尚未实现，形态以其未来交付为准对齐解析）。出处 specs/task-ingestion/spec.md「依据审计报告退役」、design.md D2/D5 | pass | 0/5 | - |
| ingest-retire-audit-missing-degrade | 审计报告缺失降级（R4b+D2）：移除缺省审计路径后运行 ingest.py --retire，退役阶段跳过而非失败——退出码 0、摘要计 skipped_by_reason.audit_unavailable>=1、候选清单不被增删。出处 specs/task-ingestion/spec.md「审计报告缺失降级」、design.md D2 | pass | 0/4 | - |
| ingest-refresh-due-marker | 季度刷新到期标记（R5+任务 1.2）：基线运行（finished_at 新鲜）候选清单不得出现 refresh_due=true；解析 ingest_config.yaml 的 refresh_cadence_days（缺省按 90），把 last_run.json 的 finished_at 回拨 cadence+10 天后重跑，候选清单须出现 refresh_due: true。出处 specs/task-ingestion/spec.md「季度刷新/刷新到期标记」、design.md D8 | pass | 0/4 | - |
| ingest-archive-fenixd-root-readonly | 外部检出只读（D6 污染防火墙）：临时 fenixd 根 2 条全齐归档，运行前后对根内全部文件做 sha256 快照对比——文件集合与内容逐字节不变（沿用 evaluation/backfill_archive.py 的 D4 只读纪律），同时候选照常产出（ro-alpha 在册）；候选与摘要只落本仓库 data/l1/ 与 evaluation/reports/ingestion/。出处 design.md D6 | pass | 0/3 | - |
| ingest-contract-test-suite-pass | 契约测试套件通过（任务 2.1）：python3 -m pytest tests/test_ingest.py -q 全绿（黑盒 CLI 契约：候选产出/幂等/跳过计数/退役标记），套件纪律同 evaluation 既有工具契约测试（tmp 自造夹具、不触网、单用例 10s 量级）。出处 tasks.md 任务 2.1、知识页 regression-suite | pass | 0/2 | - |


## 断言级豁免清单

以下失败断言被归类为非产品缺陷（不记产品 Bug），逐条列出供人工复核豁免是否掩盖真实缺陷（场景级一句话归因不足以复核）。

无非 product-bug 的被豁免失败断言。

## 本轮场景集变更

场景集与持久化集一致，无变更。

