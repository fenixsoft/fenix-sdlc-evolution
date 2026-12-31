## Why

设计稿 §8：评测集在驱动进化之前必须证明「该动的时候动、不该动的时候不动」。现有 60 格尺子尚未做过灵敏度 / 特异性检验；度量字典里「契约违例检出率 / 评审门精度」两项仍空。本 SPEC 用 5 个已知坏变体 + 2 个无关改动在 20 格上跑一批，产出预注册方向 × 实测表。

设计稿：`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`（本 SPEC 对应其 §13.2 清单）。

## What Changes

- 新增 `evaluation/meta_eval/`：坏变体臂（关 blocked-env 门、planner 只出弱 oracle、关任务书完成度门；复用既有 wo_verify_engine / wo_attribution）与无关改动臂（prompt 措辞、日志格式）的 patch/cfg 定义，每个 patch 过双向幂等校验。
- `preregister.yaml`：每臂 × 指标的预期方向与最小效应，**先于运行提交**。
- `run_meta_eval.py`：分层抽 20 格，跑 7 臂 + baseline（同格复用 P1 baseline 记录），配对 bootstrap 聚合效应。
- 报告 `evaluation/reports/meta_eval_p0/`。

## Capabilities

### New Capabilities
- `meta-eval-batch`: 评测集灵敏度与特异性首批实验

### Modified Capabilities

（无既有能力的 spec 级需求变更。）

## Impact

- evaluation/arms/
- evaluation/meta_eval/
- evaluation/reports/
- 运行成本：≈20 格 × 7 臂，预算 $300–400

## Docs Impact

```yaml
impacted_docs:
  - docs/help/guides/ablation-protocol.md
knowledge_pages: []
```
