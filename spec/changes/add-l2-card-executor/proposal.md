## Why

L2 需求卡（SPEC 08）产出了卡与验证器，但评测集缺少「让 fenix 从一张卡端到端实现」的执行器：需在空仓库里由卡生成 SPEC 四件套、以钉扎 fenix 跑到 done、再对产出跑隐藏测试与 NFR 测试。没有它，L2 只能验参考实现，不能评 fenix；第一次评估（集成阶段）需要 L2 覆盖。

设计稿：`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`（本 SPEC 对应其 §13.2 清单）。

## What Changes

- 新增 `evaluation/l2_card_exec.py`：对一张卡——建临时项目（空仓库）→ 由 `spec.md` 生成 proposal / design / specs / tasks（经 `fenix_spec.py new` + 模板填充）→ 注册并以钉扎外科医生 daemon 跑到 done / blocked（预算与超时对齐 run_replay）→ `l2b_validate.py` 对产出跑隐藏测试与 NFR → 写运行记录 `<card>.fenix.<ts>.json`。
- `bare_agent` 臂对同一张卡经 `run_bare.py` 执行，记录同 schema。
- `run_batch.py` 新增 `--layer l2b` 参数接入（与现有 `--plan` 参数互斥：带 `--layer l2b` 时按 `data/l2b/l2b_manifest.json` 生成分派 cells，不再要求 `--plan`）；2 卡 × 2 臂冒烟报告。

## Capabilities

### New Capabilities
- `l2-card-executor`: L2 需求卡端到端执行器

### Modified Capabilities

（无既有能力的 spec 级需求变更。）

## Impact

- evaluation/run_batch.py
- evaluation/run_bare.py（只读复用）
- evaluation/l2b_validate.py（只读复用）
- evaluation/reports/
- tests/

## Docs Impact

```yaml
impacted_docs:
  - docs/help/guides/ablation-protocol.md
knowledge_pages: []
```
