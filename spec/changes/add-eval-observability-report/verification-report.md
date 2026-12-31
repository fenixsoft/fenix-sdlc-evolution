# 验证报告：add-eval-observability-report

> ⚠️ 本报告由框架于 2026-12-31T08:57:24Z 自动合成（裁决 Agent 未写报告，已由框架合成），内容为结构化验证产物（report.json / .fenix-run-result.json）的忠实渲染。
> 报告时效标记（判定本报告是否属上一轮）：合成源轮次指纹：report.json@2026-12-31T08:57:24.474902+00:00+run-result@mtime1798707444504773533

## 结论：✅ 通过（verified）

**状态：verified — 16/16 场景通过，0 失败，0 错误（全部场景通过）**

全绿快道: 16/16 场景通过、0 失败 0 警告——无分类对象，跳过 judge 机械 verified

| 指标 | 数量 |
| --- | --- |
| 通过 | 16 |
| 失败 | 0 |
| 错误 | 0 |
| 产品 Bug | 0 |
| 本链增量 Token（输入） | 6.04M |
| 本链增量 Token（输出） | 0.13M |


## 场景结果

| 场景 | 描述 | 状态 | 失败断言 | 分类 |
| --- | --- | --- | --- | --- |
| report-html-blocks-complete | report_html.py 渲染设计稿 §12.3 v0 全区块集：顶栏（项目/批次/分辨率徽标 v2.1/数据新鲜度/格数/记录数）、护栏条（v2.1 在场信号「尺不匹配格数=3/停靠格数=1」渲染真实值）、Core 4 四卡（含首轮通过率 50.0% 真实单元格）、自主五卡 A0–A4、产品层雷达占位、臂对照表 + <details> 抽屉、诊断折叠区（周期计数/daemon 终态分布）；静态纪律：零 JS（无 <script>，design D1）+ <details> 交互、tabular-nums（design D2）（spec.md Requirement 批次报告渲染；tasks 1.1/1.2）。契约出处 evaluation/report_html.py:518-546（render_page 区块拼装）、274-300（顶栏/护栏）、589（spec.md Scenario null 口径同源结构）。 | pass | 0/6 | - |
| report-null-em-dash-not-zero | null 口径：metrics.json 中 rework_loop_tokens.sum = null → speed 卡对应单元格为「—」而非 0（spec.md Scenario null 口径；design D3 缺口显「—」不显 0；tasks 1.2）；同卡 wallclock median=100.0 正常显数作正对照，证明「—」确由 null 口径产生而非渲染断路。契约出处 evaluation/report_html.py:123-133（fmt 缺口渲染）、323-324（_rework_cell）。 | pass | 0/4 | - |
| report-v21-default-schema-missing-v3-em-dash | v2.1 metrics 无 schema_version 字段 → 分辨率徽标缺省显 v2.1（design D3：schema 版本从 metrics.json 读取，缺省 v2.1）；缺 v3 段（guardrails/outcome_layer/product_layer）→ 伪修复率/误修率/自主五卡 A0 全部「—」占位、雷达占位区块在场，且不误显 v3 徽标（design D3 缺字段容错；tasks 1.1）。契约出处 evaluation/report_html.py:519（schema 缺省）、289-300（护栏条）、371-386（自主五卡）、389-392（雷达占位）。 | pass | 0/4 | - |
| report-v3-schema-render | v3 schema 可渲染（design Goals：对 v2.1 与 v3 schema 均可渲染；tasks 1.1）：schema_version=v3 + guardrails（伪修复率 2.0%/误修率 1.0%）+ outcome_layer（自主五卡 A2 显数 2）+ diagnostics 段 → 各区块接通真实值；speed 卡在 spec_level.wallclock 缺失时回退 outcome_layer.lead_time.median（88.0 s），effectiveness 卡 handoff_overall 在场。契约出处 evaluation/report_html.py:316-320（_speed_cell 回退）、331-332（_handoff_cell）、289-300（护栏条）、371-386（自主五卡）、475-501（诊断区 v3 段）。 | pass | 0/3 | - |
| report-arm-table-rows-and-paired-ci | 臂对照表（spec.md Scenario 臂对照表）：5 格 × 3 臂（baseline/wo_regression/wo_attribution）→ 表体行数 = 5（data-cell-row 计数），列头含 3 臂与配对 CI（候选臂 vs baseline 显「配对CI」、baseline 自身显「CI95」）（tasks 1.1）。配对 CI 复用 bootstrap_ci.paired_bootstrap_ci（种子 42，--b-iters 500 收敛墙钟）。契约出处 evaluation/report_html.py:395-431（render_arm_table）、249-269（arm_ci_text）。 | pass | 0/5 | - |
| report-empty-runs-render-graceful | runs 目录缺失（不传 --runs）→ 记录/格数计 0、抽屉空形态（data-drawer="none"）、臂对照表空体（colspan 占位行），但顶栏/护栏/Core 4/自主五卡/雷达占位/诊断区照常渲染、退出码 0 不判错（report_html.py 契约：metrics.json 在场即可渲染，runs 只是部分数据源；与聚合器「空目录判死」口径有意区分）。契约出处 evaluation/report_html.py:159-180（load_records 容错）、427-430（空表体）、465-467（空抽屉）。 | pass | 0/5 | - |
| report-metrics-unavailable-exit-2 | 输入不可用错误契约（fail-closed 输入门）：metrics.json 为非法 JSON / 文件缺失 → 退出码 2 + stderr「错误: metrics.json 不可用」，且不产出报告文件（与聚合器空目录、索引器目录缺失的退出码 2 口径一致：2=infra/输入失败，沿用既有退出码约定）。契约出处 evaluation/report_html.py:562-568（读取与校验）、38（退出码契约注释）。 | pass | 0/5 | - |
| report-size-under-2mb-full-drawer | 单文件 < 2MB（design Goals 零外部依赖、可归档、单文件 < 2MB；tasks 4.1 口径）：12 条记录（6 格 × 2 臂，各含 60 场景结果）默认抽屉内嵌（形态 full、scenario_results 原样内嵌）渲染产物 < 2MB。契约出处 evaluation/report_html.py:59（MAX_REPORT_BYTES）、573-580（大小护栏主路径）。 | pass | 0/5 | - |
| report-drawer-degradation-summary | 抽屉降级路径（design Risks：runs 数量大导致 HTML 过大 → 抽屉 JSON 按 arm 分片，超限降级为每格摘要）：--max-embed-bytes 500 强制单臂内嵌超限 → 页面标注「抽屉形态：summary」，内嵌 JSON 变每格摘要（tokens_total 摘要字段在场、原始 scenario_results 不再内嵌），产物仍 < 2MB。契约出处 evaluation/report_html.py:450-468（render_drawers 降级）、434-447（_arm_summaries）。 | pass | 0/6 | - |
| index-three-batches-complete-columns | 索引完整（spec.md Scenario 索引完整；tasks 2.1）：reports/ 下 3 个批次目录（2 全量 + 1 仅 report.html 稀疏批）→ index.html 含 3 行（data-batch-row 计数），列头「批次/日期/臂数/格数」齐备，全量行含 report.html 链接且臂数=spec_level 键数（1）、格数=runs 唯一 spec 数（2）；稀疏批次缺口显「—」不显 0（design D3 同口径）；脚注 3 个批次。契约出处 evaluation/report_index.py:105-141（discover_batches/render）。 | pass | 0/10 | - |
| index-missing-reports-dir-exit-2 | 索引错误路径：--reports-dir 不存在 → 退出码 2 + stderr「错误: reports 目录不存在: …」且不产出 index.html（与渲染器/聚合器输入门同口径，2=infra/输入失败）。契约出处 evaluation/report_index.py:150-153（存在性校验）、21（退出码契约注释）。 | pass | 0/3 | - |
| finalize-generates-report-with-all-cells | 批末自动生成（spec.md Scenario 自动生成；tasks 2.2）：run_batch --finalize-only（账本 3 行 + tmp 隔离 --runs-root/--reports-root，不触真实 runs/reports/沙箱/daemon）→ reports/<batch>/report.html 存在且含该批所有格（cell-a/cell-b），批末链（本批 runs 归档 3 条 → aggregate_metrics → repeatability → report_html → report_index）产物齐备（metrics.json/repeatability.json/runs 归档），索引页含该批行、报告顶栏批次名正确。契约出处 evaluation/run_batch.py:313-355（finalize_reports）、386-390（--finalize-only 收口分支）。 | pass | 0/9 | - |
| finalize-fail-open-empty-ledger | fail-open（spec.md Requirement 批末自动生成「失败不阻断批次（fail-open 日志）」；tasks 2.2）：空账本（无任何 runs）→ 批次收口退出码仍 0，批末链各步失败只向 stderr 留痕「不阻断批次」，且不产出假报告（report.html/metrics.json 均不存在；metrics.json 未产出时跳过 report_html 渲染）。契约出处 evaluation/run_batch.py:273-285（_run_step fail-open）、330-349（archive 容错与 metrics 缺失跳过）、386-390（收口恒 0）。 | pass | 0/3 | - |
| p1-baseline-report-v0-evidence | P1 baseline v0 证据在库（tasks 3.1）：evaluation/reports/p1_baseline/report.html + evaluation/reports/index.html 已提交——30 格（data-cell-row 计数 30，与批次计划 30 格一致）、45 条运行记录、baseline 臂列、v2.1 分辨率徽标、诊断折叠区与 <details> 交互在场、单文件 < 2MB（实测约 210KB）、索引含 p1_baseline 行（1 个批次）。契约出处 evaluation/reports/p1_baseline/report.html（产物本体）、tasks.md 3.1。 | pass | 0/8 | - |
| report-tests-suite-green | 黑盒契约套件一键全绿（tasks 4.1）：python3 -m pytest tests/test_report_html.py -q 退出码 0，stdout 含「N passed」（N≥1，本套件 8 例：null 口径/缺段占位/臂表行数+配对CI/索引 3 行/索引错误路径/<2MB/finalize 全格/fail-open）且不含 failed\|error。套件形态与 tests/ 既有纪律一致（subprocess 黑盒、tmp 自造夹具、单用例 ≤10s）。契约出处 tests/test_report_html.py:89-259（8 个契约用例）。 | pass | 0/3 | - |
| docs-readme-protocol-registration | 文档登记（tasks 4.2）：evaluation/README.md 模块表登记 report_html.py（批次静态观测报告渲染器）与 report_index.py（跨批报告索引页生成器）并附手工重生成用法（python3 evaluation/report_html.py --metrics …）；docs/help/guides/ablation-protocol.md 新增 §5.4 报告小节——批末自动生成链、fail-open 不阻断批次、--finalize-only 断点续跑补生成、落点 evaluation/reports/<批次>/。契约出处 evaluation/README.md:15-16、58-60；docs/help/guides/ablation-protocol.md:97-105。 | pass | 0/9 | - |

## 本轮场景集变更

场景集与持久化集一致，无变更。

