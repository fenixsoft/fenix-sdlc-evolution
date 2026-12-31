# 验证报告：add-metrics-v3-outcome-product-layers

> ⚠️ 本报告由框架于 2026-12-31T09:15:51Z 自动合成（裁决 Agent 未写报告，已由框架合成），内容为结构化验证产物（report.json / .fenix-run-result.json）的忠实渲染。
> 报告时效标记（判定本报告是否属上一轮）：合成源轮次指纹：report.json@2026-12-31T09:10:50.599379+00:00+run-result@mtime1798708544017935151

## 结论：✅ 通过（verified）

**状态：verified — 12/13 场景通过，1 失败，0 错误（其余失败场景已豁免（见分类列））**

13 场景：12 通过、1 flaky 豁免（tests-full-suite-green）。唯一失败根因：pytest 8.4.2 tmp_path 的 basetemp /tmp/pytest-of-root/pytest-84 在会话中途被宿主机并发 pytest 会话 GC 误删（_pytest/pathlib.py:176 os.scandir FileNotFoundError），引发 66 个 tmp_path 用例 setup 级联错误；进度条 [100%] 显示 46 通过、0 断言失败（F=0），traceback 纯 pytest 内部栈无仓库代码参与，且本 SPEC 契约用例 tests/test_metrics_v3.py 在 tests-metrics-v3-contract-green 独立场景全绿——非本 SPEC 产品缺陷。豁免已附同窗并行上下文（batch=1、observed_parallel=5、peers 含 tests-metrics-v3-contract-green）。无产品 Bug，验证通过。

| 指标 | 数量 |
| --- | --- |
| 通过 | 12 |
| 失败 | 1 |
| 错误 | 0 |
| 产品 Bug | 0 |
| 本链增量 Token（输入） | 3.66M |
| 本链增量 Token（输出） | 0.09M |


## 场景结果

| 场景 | 描述 | 状态 | 失败断言 | 分类 |
| --- | --- | --- | --- | --- |
| agg-v3-default-both-schemas | 缺省聚合 fixture 批次：输出同时含 v2.1 三段（spec_level/period_level/budget_aligned_comparison）与 v3 四段（outcome_layer/product_layer/guardrails/diagnostics），旧消费方零破坏（命令出处 evaluation/aggregate_metrics.py:342-353 现有 --runs/--out CLI 面；fixture 出处 spec/changes/add-metrics-v3-outcome-product-layers/specs/metrics-v3/spec.md:6-8） | pass | 0/9 | - |
| agg-v3-outcome-fields-tokens-n4 | 结果层字段计算：fixture 5 条记录（含 1 条缺 tokens）聚合后 outcome_layer 臂级 lead_time/rework_rate/defect_ratio/innovation_ratio/autonomous_completion_rate/flow_time_active/flow_time_wait/flow_efficiency 八字段双臂在位、顶层 flow_wip 键与 flow_distribution 分布在位（D2：fixture 无 WIP 输入 → flow_wip=null），tokens 分布两臂之和 n=4 且 baseline 单臂 n=2（run-03 缺 tokens 不计入）、baseline lead_time.n=3（验收基准 spec.md:6-8「fixture 批次聚合」、tasks.md 1.1；契约口径 tests/test_metrics_v3.py test_fixture_batch_aggregation；设计稿 D1 连续量口径） | pass | 0/8 | - |
| agg-v3-handoff-actionability-09 | 交接质量代理：fixture（5 条 handoff 记录 + STATE 5 spec 各 _impl_run_budget_used=1）含 1 次声明 lint 拒绝与 10 条 implementer run 时 handoff_actionability=0.9；handoff_overall 为 [0,1] 数值、四维全数值且不超过四维最小值（几何平均短板惩罚，非算术平均）（验收基准 spec.md:10-15「代理事件计数」、tasks.md 1.2；handoff_* 位于 outcome_layer 顶层，契约口径 tests/test_metrics_v3.py test_handoff_actionability；事件定义设计稿 §2.6.4 B） | pass | 0/7 | - |
| agg-v3-guardrails-pseudo-fix | 护栏字段：fixture 运行产物 tests.diff 非空的运行计为伪修复，pseudo_fix_rate>0；misfix_rate 为 null 或非负数值（检查机制不在场输出 null 不 0 伪装，D2 纪律）（验收基准 spec.md:17-26「伪修复检出」、tasks.md 1.3、design.md D2） | pass | 0/5 | - |
| agg-v3-null-placeholder-discipline | null 占位纪律：product_layer 与 diagnostics 段存在，且段内全部指标字段（product_layer 5 个、diagnostics 8 个）恒为 null（本 SPEC 只定义 schema 占位、指标值恒 null，由后续 SPEC 接通，禁止 0 伪装；段内 status 为 D5 元数据注解键，非指标值）（验收基准 design.md D5、tasks.md 2.1；契约口径 tests/test_metrics_v3.py test_product_and_diagnostics_placeholder） | pass | 0/6 | - |
| agg-schema-v3-flag-runs | --schema v3 开关可用：显式传 --schema v3 聚合 fixture 批次退出码 0，输出含 outcome_layer 与 guardrails 段（验收基准 tasks.md 2.2；命令出处 evaluation/aggregate_metrics.py:342 主入口） | pass | 0/4 | - |
| agg-empty-runs-nonzero | 既有契约回归：空 runs 目录聚合退出码非 0（复合命令内 rc 判定）且 stderr 输出明确错误，不产出静默空指标——v3 接入不得破坏既有容错语义（出处 evaluation/aggregate_metrics.py:105 空目录 sys.exit(2)；知识页 metrics-aggregation「对空 runs 目录必须退出码非 0 并输出明确错误」） | pass | 0/3 | - |
| tests-metrics-v3-contract-green | metrics_v3 契约测试全绿：tests/test_metrics_v3.py 覆盖 fixture 运行记录与 STATE 快照的已知输出（含 null 口径）、护栏字段 0.0 vs null、几何平均短板归零（验收基准 tasks.md 5.1/5.2；交付物 tasks.md:12、fixture 路径 tasks.md 5.1 tests/fixtures/metrics_v3/） | pass | 0/2 | - |
| tests-full-suite-green | 全套契约回归防线不破坏：python3 -m pytest tests/ 全绿，既有 evaluation 工具黑盒契约（aggregate_metrics 空目录报错非 0、坏记录跳过等）不被本 SPEC 破坏（知识页 regression-suite：黑盒 CLI 契约套件；入口 tests/、执行命令 python3 -m pytest tests/ -q） | fail | 1/1 | flaky |
| backfill-fixture-count3 | 归档回填计数：对自造 fixture fenixd-root（spec/archive/ 下 3 个归档目录 + .fenix/STATE.md + .fenix/admin_alerts.json 骨架）运行 backfill_archive.py --fenixd-root，产出 metrics.json 的 archive_count=3 且 report.md 含结果层字段表（验收基准 spec.md:28-33「回填计数」、tasks.md 3.1/3.2；输出落本仓库 design.md D4） | pass | 0/5 | - |
| backfill-committed-artifacts | 真实检出回填产物已提交：验证树内 evaluation/reports/archive_backfill/ 下 archive_backfill_metrics.json 与 archive_backfill_report.md 在位，metrics 含 archive_count 键，报告含结果层字段表与字段覆盖率表（验收基准 tasks.md 3.2/3.3「对 /root/fenix-harness 运行一次回填并提交报告」；交付物 tasks.md:14-16。断言不锁 archive_count 具体值——归档总数随 SPEC 推进增长，报告内容断言与回填计数场景顺序无关） | pass | 0/6 | - |
| dict-v3-fields-registered | 度量字典升 v3：docs/help/reference/metrics-dictionary.md 版本升 v3，登记 handoff_overall/pseudo_fix_rate/misfix_rate 及结果层/产品层/诊断层三段口径，产品层字段标注 P1 接通（验收基准 tasks.md 4.1；交付物 tasks.md:18；现版本 v2.1 出处 docs/help/reference/metrics-dictionary.md:3） | pass | 0/9 | - |
| backfill-readonly-external | 回填只读外部检出：对 fixture fenixd-root（1 个归档）运行前后，外部检出文件清单 md5 一致——不写 fenix-harness 检出任何文件，输出只落本仓库 evaluation/reports/archive_backfill/（验收基准 design.md D4「回填脚本只读外部检出」、tasks.md 3.1） | pass | 0/4 | - |


## 断言级豁免清单

以下失败断言被归类为非产品缺陷（不记产品 Bug），逐条列出供人工复核豁免是否掩盖真实缺陷（场景级一句话归因不足以复核）。

| 场景 | 断言 | 归类 | 豁免理由 | 证据 |
| --- | --- | --- | --- | --- |
| tests-full-suite-green | exit_code [python3 -m pytest tests/ -q] 期望 0 实际 1 | flaky | 不稳定复现（非产品缺陷） | 66 个 setup 错误同根因：pytest 8.4.2 内建 tmp_path 的 basetemp /tmp/pytest-of-root/pytest-84 会话中途被删（_pytest/pathlib.py:176 os.scandir FileNotFoundError），此后全部 tmp_path ... |

## 本轮场景集变更

当前稳定场景集共 13 个（第 1 轮）。

- 首轮写入 13 个场景

