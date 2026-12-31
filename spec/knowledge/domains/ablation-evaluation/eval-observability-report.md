# 评测静态观测报告
<!-- knowledge: capability=eval-observability-report rev=1
     sources=spec/changes/add-eval-observability-report -->

把每批评测结果渲染为人可读的静态 HTML：批次报告 + 跨批索引，
观测面长在评测器侧，不进 fenix Dashboard。

## 规则

- 观测面属评测器，以可归档的静态 HTML 报告交付；纯 HTML+CSS、零外部
  依赖，交互只用 `<details>` 折叠，无 JS。
- 批次报告由 `evaluation/report_html.py` 从
  `evaluation/reports/<batch>/metrics.json` 与 `evaluation/runs/*.json`
  渲染为 `evaluation/reports/<batch>/report.html`。
- 区块集：顶栏（分辨率徽标 + 数据新鲜度）、护栏条、Core 4 + 自主五卡、
  产品层雷达占位、臂对照表（列头含各臂与配对 CI，配 `<details>` 抽屉）、
  诊断折叠区。
- 数据缺口口径：字段缺失或值为 null 时单元格显「—」，不显 0（如
  `rework_loop_tokens.sum = null` →「—」）。
- 臂对照表：表体行数 = 批次格数 N，列头含 M 臂与配对 CI。
- schema 版本从 metrics.json 读取，缺省按 v2.1；对 v2.1 与 v3 两种
  schema 的 metrics 均可渲染。
- 索引页由 `evaluation/report_index.py` 产出
  `evaluation/reports/index.html`，列出 `reports/` 下全部批次及各自
  日期、臂数、格数。
- `evaluation/run_batch.py` 在批次收尾时自动调用报告生成；生成失败不阻断
  批次（fail-open，仅记日志）。

## 关键行为

- 数值一律 tabular-nums 等宽渲染，表格为主视图。
- 报告单文件 < 2MB：runs 数量过大时抽屉内嵌 JSON 按 arm 分片，超限时
  只嵌摘要。

## 代码锚点

- 主实现：`evaluation/report_html.py`、`evaluation/report_index.py`
- 单源符号：无独立单源符号（两入口脚本各自完整承担渲染）
- 消费方：`evaluation/run_batch.py`（批末自动调用）；产物为
  `evaluation/reports/<batch>/report.html` 与 `evaluation/reports/index.html`
- 守卫测试：`tests/test_report_html.py`（null 口径、缺字段、臂表行列、
  索引行数、2MB 上限、批末自动生成与 fail-open 均有用例）

## 溯源

- 2026-12-31 add-eval-observability-report（spec/changes/add-eval-observability-report/）：新建本页——批次报告渲染、索引页、批末自动生成与缺口「—」口径
