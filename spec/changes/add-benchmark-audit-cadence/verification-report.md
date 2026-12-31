# 验证报告：add-benchmark-audit-cadence

> ⚠️ 本报告由框架于 2026-12-31T12:15:36Z 自动合成（裁决 Agent 未写报告，已由框架合成），内容为结构化验证产物（report.json / .fenix-run-result.json）的忠实渲染。
> 报告时效标记（判定本报告是否属上一轮）：合成源轮次指纹：report.json@2026-12-31T12:15:36.884945+00:00+run-result@mtime1798719336925162641

## 结论：✅ 通过（verified）

**状态：verified — 8/8 场景通过，0 失败，0 错误（全部场景通过）**

全绿快道: 8/8 场景通过、0 失败 0 警告——无分类对象，跳过 judge 机械 verified

| 指标 | 数量 |
| --- | --- |
| 通过 | 8 |
| 失败 | 0 |
| 错误 | 0 |
| 产品 Bug | 0 |
| 本链增量 Token（输入） | 0.82M |
| 本链增量 Token（输出） | 0.03M |


## 场景结果

| 场景 | 描述 | 状态 | 失败断言 | 分类 |
| --- | --- | --- | --- | --- |
| audit-tool-invocable | 审计器 CLI 入口可调用：--help 自检退出 0，usage 行含脚本名（交付 evaluation/benchmark_audit.py，tasks 1.1；对齐 evaluation 工具 argparse 惯例） | pass | 0/2 | - |
| audit-schema-and-template | 报告 schema 与模板落盘：benchmark_audit_schema.json 为可解析 JSON 且登记 needs_attention 字段，benchmark_audit_template.md 存在（tasks 1.2） | pass | 0/3 | - |
| audit-readme-registration | evaluation/README.md 登记 benchmark_audit.py 模块、季度审计命令与 reports/benchmark_audit_* 产物路径，并记载可解性抽样比例可配（缺省 10%，design D1；tasks 2.2） | pass | 0/4 | - |
| audit-docs-protocol-section | docs/help/guides/ablation-protocol.md 新增「§9 腐化审计节律」（季度节律、四类检查、抽样比例、阈值与 needs_attention 处置），既有 §8 人工步骤一节原样保留（tasks 2.1） | pass | 0/6 | - |
| audit-contract-suite | tests/test_benchmark_audit.py 黑盒契约套件全绿（subprocess 驱动、夹具自造不依赖真实数据、不触网络，对齐评测工具回归防线纪律，tasks 1.3） | pass | 0/2 | - |
| audit-corruption-repair-detection | 腐化检出：fixture 中 1 卡隐藏测试在参考实现上失败，该卡被标 action: repair 且报告计数 +1（specs/benchmark-audit/spec.md 腐化检出场景，tasks 1.3 fixture a）；以 pytest -v -k corruption 锚定对应测试节点（实际节点名 test_scenario_corruption_detected，2026-12-31 修复出题期臆测的 -k repair 关键词） | pass | 0/3 | - |
| audit-threshold-needs-attention | 阈值触发：fixture 30 卡中 4 卡需修复（≈13.3% > 10% 阈）时报告 needs_attention: true（specs/benchmark-audit/spec.md 阈值场景；design D2）；以 pytest -v -k threshold 锚定对应测试节点（实际节点名 test_scenario_threshold_30_cards_4_broken，节点内部断言 needs_attention: true；2026-12-31 修复出题期臆测的 -k needs_attention 关键词） | pass | 0/3 | - |
| audit-regression-suite-green | 全套件回归不破：新增 tests/test_benchmark_audit.py 并入 tests/ 后整套 pytest 仍全绿，守住评测工具回归防线（knowledge: regression-suite；单用例 10s 量级、整套 <60s 口径） | pass | 0/2 | - |

## 本轮场景集变更

当前稳定场景集共 8 个（第 1 轮）。

- 首轮写入 8 个场景

