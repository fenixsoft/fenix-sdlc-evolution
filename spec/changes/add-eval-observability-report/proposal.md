## Why

设计稿 §12（v2.3 修正）：观测面属于评测器，不进 fenix Dashboard。v0 用每批静态 HTML 报告即可覆盖 Core 4 + 自主五卡、护栏条、臂对照表与诊断折叠区；现有 `evaluation/reports/p1_baseline/metrics.json` v2.1 与 `evaluation/runs/*.json` 已能渲染大部分区块。

设计稿：`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`（本 SPEC 对应其 §13.2 清单）。

## What Changes

- 新增 `evaluation/report_html.py`：从 `evaluation/reports/<batch>/metrics.json` + `evaluation/runs/*.json` 渲染 `report.html`（纯 HTML+CSS，`<details>` 折叠，内嵌 JSON 供抽屉），区块依设计稿 §12.3。
- 新增 `evaluation/report_index.py`：跨批索引 `evaluation/reports/index.html`。
- `run_batch.py` 批末自动调用报告生成。
- 对 P1 baseline 重生成 `report.html` 作 v0 证据。

## Capabilities

### New Capabilities
- `eval-observability-report: 评测静态观测报告

### Modified Capabilities

（无既有能力的 spec 级需求变更。）

## Impact

- evaluation/run_batch.py
- evaluation/reports/
- tests/

## Docs Impact

```yaml
impacted_docs:
  - docs/help/guides/ablation-protocol.md
knowledge_pages: []
```
