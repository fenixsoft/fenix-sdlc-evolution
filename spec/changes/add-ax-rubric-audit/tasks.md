# Tasks: add-ax-rubric-audit — AX 交接质量量表审计

## Deliverables

```yaml
- path: evaluation/ax/rubric.md
  kind: new
- path: evaluation/ax/judge.py
  kind: new
- path: evaluation/ax/kappa.py
  kind: new
- path: evaluation/ax/sample_audit.py
  kind: new
- path: evaluation/ax/anchor_set.jsonl
  kind: new
- path: evaluation/reports/ax_audit_smoke/ax_audit_smoke_report.md
  kind: new
- path: tests/test_ax.py
  kind: new
- path: docs/help/guides/ablation-protocol.md
  kind: modify
```

## 1. rubric

- [ ] 1.1 写 `evaluation/ax/rubric.md`：六车道 × CAFE 四维的 1–5 锚点与评分协议（异族 judge、Security 门）

## 2. judge 与 κ

- [ ] 2.1 `judge.py`：读转录与交接物，按 rubric 打分并给 rationale；配置项 `judge_model_family` 与被评车道比对
- [ ] 2.2 `kappa.py`：加权 κ，缺人工分 null
- [ ] 2.3 `sample_audit.py`：分层抽样

## 3. 锚定集

- [ ] 3.1 从既有 runs 抽 30 条转录写入 `anchor_set.jsonl`，附独立 judge 临时分与 `human_rated: false`

## 4. 冒烟与文档

- [ ] 4.1 对 5 条转录运行审计出 `evaluation/reports/ax_audit_smoke/ax_audit_smoke_report.md`
- [ ] 4.2 `tests/test_ax.py`：四维输出 / 安全门 / κ null
- [ ] 4.3 协议 §2.6 A 与「人工步骤：锚定集评分」
