## Why

设计稿 §2.6.1 D：下游结果金标——裸 implementer 拿 fenix 交接物 vs 参考交接物的表现差 = 交接物有效性赤字。只对 L2 的 10 张卡做。

设计稿：`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`（本 SPEC 对应其 §13.2 清单）。

## What Changes

- `evaluation/reference_spec_compare.py`：10 张卡 × {fenix 产出 SPEC, reference_spec.md} 两臂裸 implementer（fenix 臂输入为各卡经 fenix 循环产出的 SPEC 四件套前置产物）→ pass / tokens → 差值 + CI。
- 报告。

## Capabilities

### New Capabilities
- `reference-spec-gold`: 参考 SPEC 金标对照实验

### Modified Capabilities

（无既有能力的 spec 级需求变更。）

## Impact

- evaluation/
- evaluation/reports/
- 运行成本 ≈20 run

## Docs Impact

```yaml
impacted_docs:
  - docs/help/guides/ablation-protocol.md
knowledge_pages: []
```
