## Why

设计稿 §4 L2 路 B：这是整个评测集唯一不可自动化的投入，也是波次 2 的前置。每张卡 = 真实风格不完整需求 + 实现无关规格（REQ-ID）+ 隐藏功能测试 + NFR 黑盒测试 + 参考实现 + ISO 5055 静态基线 + 参考 SPEC。采用 E2E-SWE 方法：agent 起草、独立 agent 从文本盲解验证可解性。

设计稿：`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`（本 SPEC 对应其 §13.2 清单）。

## What Changes

- `data/l2b/cards/<family>-<nn>/`：30 张卡，6 族（web / api / cli / lib / migration / cross）× 5，每族按预期验证场景数分三档（≤3 / 4–8 / >8）。
- 每卡：`spec.md`（REQ-ID，实现无关）、`hidden_tests.py`、`nfr_tests.py`（可维护性阈值相对参考 / 安全扫描规则 / 性能预算）、`reference.tar`（参考实现）、`card.yaml`（元数据 + ISO 5055 基线）、`reference_spec.md`（供金标对照）。
- `evaluation/l2b_validate.py`：隐藏测试在参考实现上全绿；盲解模式用裸 agent 从 spec.md 在空工作区实现并跑隐藏测试。
- `data/l2b/l2b_manifest.json` 与作者报告。

## Capabilities

### New Capabilities
- `l2-cards: L2 绿地需求卡与隐藏测试

### Modified Capabilities

（无既有能力的 spec 级需求变更。）

## Impact

- data/l2b/
- evaluation/l2b_validate.py
- tests/
- 人工步骤：卡的质量复核在 approve 门（见协议「人工步骤」）

## Docs Impact

```yaml
impacted_docs:
  - docs/help/guides/ablation-protocol.md
knowledge_pages: []
```
