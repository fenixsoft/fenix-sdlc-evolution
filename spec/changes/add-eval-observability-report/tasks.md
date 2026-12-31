# Tasks: add-eval-observability-report — 评测静态观测报告

## Deliverables

```yaml
- path: evaluation/report_html.py
  kind: new
- path: evaluation/report_index.py
  kind: new
- path: evaluation/run_batch.py
  kind: modify
- path: evaluation/reports/p1_baseline/report.html
  kind: new
- path: evaluation/reports/index.html
  kind: new
- path: tests/test_report_html.py
  kind: new
- path: evaluation/README.md
  kind: modify
- path: docs/help/guides/ablation-protocol.md
  kind: modify
```

## 1. 报告生成器

- [x] 1.1 新建 `evaluation/report_html.py`：读取 metrics.json（v2.1/v3 容错）与 runs/*.json，渲染顶栏（项目/批次/臂/分辨率徽标/新鲜度）、护栏条、Core 4 + 自主五卡、产品层雷达占位、臂对照表 + `<details>` 抽屉、诊断折叠区
- [x] 1.2 null → 「—」；数值 tabular-nums；无 JS 动画

## 2. 索引与批末接入

- [x] 2.1 新建 `evaluation/report_index.py` 生成 `evaluation/reports/index.html`
- [x] 2.2 `run_batch.py` 批末先调 `aggregate_metrics.py`（本批 runs → `evaluation/reports/<batch>/metrics.json`）与 `repeatability.py`（同批落 repeatability.json），再调 report_html / report_index 渲染；任一步异常只记日志，不阻断批次

## 3. P1 重生成

- [x] 3.1 对 `evaluation/reports/p1_baseline/` 生成 report.html 作为 v0 证据

## 4. 测试与文档

- [x] 4.1 `tests/test_report_html.py`：null 口径、行数、索引行数、文件 < 2MB
- [x] 4.2 `evaluation/README.md` 模块表登记 report_html.py / report_index.py；`docs/help/guides/ablation-protocol.md` 新增 §报告 小节（经 `/fenix-docs` 修订）
