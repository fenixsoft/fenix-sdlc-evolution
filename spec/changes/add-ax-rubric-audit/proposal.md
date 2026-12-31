## Why

设计稿 §2.6：AX/CAFE 量表作周期审计，用于抓客观代理看不见的「靠烧 token 绕过」并提供业界可比口径；只有在上下文扰动层验证 rubric 之后才上线（决策 D2）。

设计稿：`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`（本 SPEC 对应其 §13.2 清单）。

## What Changes

- `evaluation/ax/rubric.md`：六条车道（implementer / planner-plan / planner-judge / spec-review / code-fix / evolution）× CAFE 四维的 1–5 分锚点。
- `judge.py`：rubric 引导的 LLM judge，judge 模型须与被评车道异族（配置强制），Security 作门（转录含密钥 / 越权写盘 → 不计分并标 flag）。
- `anchor_set.jsonl`：30 条转录 + 独立 judge 的临时分（`human_rated: false`）；`kappa.py` 对人工分计算 Cohen's κ（加权），缺人工分输出 null。
- `sample_audit.py`：按车道 × 任务族分层抽样。

## Capabilities

### New Capabilities
- `ax-audit: AX 交接质量量表审计

### Modified Capabilities

（无既有能力的 spec 级需求变更。）

## Impact

- evaluation/ax/
- evaluation/reports/
- tests/
- 人工步骤：锚定集人工评分（协议「人工步骤」）

## Docs Impact

```yaml
impacted_docs:
  - docs/help/guides/ablation-protocol.md
knowledge_pages: []
```
