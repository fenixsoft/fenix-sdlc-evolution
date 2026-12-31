# 基准腐化审计报告 — {{quarter}}

> 生成时间：{{generated_at}} · 审计池：`{{pool}}`（{{pool_cards}} 卡）
> 抽样种子：`{{audit_seed}}`（确定性口径：sha256("{{audit_seed}}|<卡id>") 十六进制排名，同种子同池必抽到同一组卡）
> 协议：`docs/help/guides/ablation-protocol.md` §9 · schema：`evaluation/reports/benchmark_audit_schema.json`

## 1. 结论与处置

**needs_attention：{{needs_attention_text}}**

| 结局 | 卡数 |
|---|---|
| ok（健康） | {{ok_n}} |
| repair（可修复损坏） | {{repair_n}} |
| retire（镜像级损坏） | {{retire_n}} |
| unsolvable（可解性复验失败） | {{unsolvable_n}} |
| **退役/修复比例** | **{{action_ratio_pct}}**（告警阈值 {{threshold_pct}}，协议健康线：< 10%） |

处置口径：repair 条目按原因修复后重跑本审计直至全绿；retire / unsolvable 条目提交人工审阅定夺退役或重写（`evaluation/ingest.py --retire` 按同词表把命中条目在 L1 候选清单中标 `retired: true`，人工审阅为最终闸门）。

## 2. 退役 / 修复清单

| 卡 | action | 原因 |
|---|---|---|
{{findings_table_rows}}

## 3. 可解性抽样复验（design D1：比例 {{sample_ratio_pct}}）

{{solvability_section}}

## 4. 全量明细

| 卡 | action | 镜像可构建 | 隐藏测试绿 | 尺子有效 | 可解性 | 原因摘要 |
|---|---|---|---|---|---|---|
{{tasks_table_rows}}

## 5. 已知局限（诚实声明）

- 当前审计面为 L2-B 卡池（`data/l2b/cards/`，六件卡结构）：其镜像可构建 / 隐藏测试绿 / 尺子有效 / 可解性四类检查全部本地可机械判定。Path 2（沙箱重建回放）与 L2-A（上游仓缓存三端复验）的复验需外部环境与真跑预算，不在本工具范围内，属后续扩展。
- 可解性复验的「独立 agent」由 `--solve-cmd` 提供派发命令，本工具不内嵌任何模型调用；缺席时整段 skipped（不计分母），不代表可解性已验证。
- 镜像可构建在本口径下指卡的参考工作区装配体（安全解包 + 测试文件可编译），不覆盖 SWE-bench 式容器镜像构建；两类「镜像」的映射随评测集形态演进复核。
