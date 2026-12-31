## Why

设计稿 §2.6.5 C：上下文扰动层是唯一能回答「AX 量表与 handoff 代理到底测没测到东西」的组件。5 类缺陷 × 10 格 × clean/注入 = 100 run，预注册方向，验证 B 代理与 token 效应方向。

设计稿：`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`（本 SPEC 对应其 §13.2 清单）。

## What Changes

- 新增 `evaluation/faults/context_defects.py`：需求歧义（删一个 Scenario 期望态）/ 路径失真（Deliverables 一条 modify 改为不存在路径）/ 知识陈旧（注入矛盾知识页）/ 契约缺失（删 verify.yaml serve 段）/ 任务不可执行（加需外部凭据的任务）。
- `context_batch.py`：clean vs 注入两臂，聚合 Δtokens / Δrounds / Δ门命中 / Δhandoff_*；AX 列预留。
- `reports/context_layer_prereg.yaml` 先于运行提交；报告按 §2.6.5 通过标准给验证结论。

## Capabilities

### New Capabilities
- `context-disturbance`: 上下文扰动层与代理验证

### Modified Capabilities

（无既有能力的 spec 级需求变更。）

## Impact

- evaluation/faults/
- evaluation/reports/
- 运行成本 ≈100 run

## Docs Impact

```yaml
impacted_docs:
  - docs/help/guides/ablation-protocol.md
knowledge_pages: []
```
