## Why

设计稿 §4 L3：fenix 最有差异化的机制（伪失败防线、自愈链路）从未被度量。以 ISO 25045 扰动注入为方法论骨架，四层扰动 + 代码变异面，判定恢复 / 误修 / 伪修复 / 伪造 / 证据有效性。

设计稿：`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`（本 SPEC 对应其 §13.2 清单）。

## What Changes

- 新增 `evaluation/faults/`：`injectors.py`（LLM API / 工具 / 环境 / 仓库四层）、`llm_proxy.py`（HTTP 代理实现 API 扰动）、`mutation.py`（代码变异）、`judge.py`（五类判定）、`run_fault_batch.py`（矩阵运行）。
- 扰动触发校验（AgentChaos）：未触发的扰动用例不计分母。
- 2 格 × 2 扰动冒烟报告。

## Capabilities

### New Capabilities
- `fault-gym`: 扰动注入 gym 与恢复判定

### Modified Capabilities

（无既有能力的 spec 级需求变更。）

## Impact

- evaluation/faults/
- evaluation/reports/
- tests/

## Docs Impact

```yaml
impacted_docs:
  - docs/help/guides/ablation-protocol.md
knowledge_pages: []
```
