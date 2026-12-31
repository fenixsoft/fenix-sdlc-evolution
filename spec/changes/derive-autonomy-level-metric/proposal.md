## Why

设计稿 §13.5：自主级别是评测构念，由评测器从 fenix 既有记录独立派生，不写入 fenix（产品自报等于自评）。A0–A4 五级借 Soei 证据门思路。

设计稿：`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`（本 SPEC 对应其 §13.2 清单）。

## What Changes

- 新增 `evaluation/autonomy_level.py`：从 STATE.md / admin_alerts.json / 审批记录算每 SPEC 人工触点 → A0–A2；L3 报告存在时给 A3 证据；接受门记录存在时给 A4 证据；输出级别 + 证据清单。
- `metrics_v3.py` outcome_layer 增 `autonomy_level` 与项目级分布，经 `aggregate_metrics.py` 接入（装载 admin_alerts 传入 v3_sections）。

## Capabilities

### New Capabilities
- `autonomy-level: 自主级别派生指标

### Modified Capabilities

（无既有能力的 spec 级需求变更。）

## Impact

- evaluation/aggregate_metrics.py
- evaluation/metrics_v3.py
- docs/help/reference/metrics-dictionary.md
- tests/

## Docs Impact

```yaml
impacted_docs:
  - docs/help/reference/metrics-dictionary.md
knowledge_pages: []
```
