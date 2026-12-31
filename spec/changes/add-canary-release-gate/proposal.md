## Why

设计稿 §4 L4：私有金丝雀只在发布门运行，季度轮换 1/3，是抗过拟合的最后一道闸。

设计稿：`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`（本 SPEC 对应其 §13.2 清单）。

## What Changes

- `evaluation/canary.py`：从 L1/L2 池分层抽样进 `evaluation/canary/set.json`（只存 ID 与哈希），季度轮换，轮出者并入可见池。
- `evaluation/release_gate.py`：对候选 harness 提交跑金丝雀 + replay + L0 → 门报告（fail-closed）。
- 报告 schema 与测试。

## Capabilities

### New Capabilities
- `canary-release-gate: 金丝雀集与发布门

### Modified Capabilities

（无既有能力的 spec 级需求变更。）

## Impact

- evaluation/canary/
- evaluation/reports/
- tests/

## Docs Impact

```yaml
impacted_docs:
  - docs/help/guides/ablation-protocol.md
knowledge_pages: []
```
