## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 full；依赖：无。执行时机：立即。

## Goals

- 每类扰动可编程注入且可验证已触发
- 判定全部机械，不依赖 LLM

## Decisions

- D1 API 扰动经本地 HTTP 代理注入，不改源码
- D2 恢复 = 撤除扰动后回到 known-good（git 状态 + 测试全绿）
- D3 证据有效性：使用受影响事实前是否有机会观察反证；否则不计分母
- D4 fault 运行记录落 `evaluation/faults/runs/`（命名沿用 `<spec>.<fault>.<ts>.json`），不写入共享 `evaluation/runs/`：后者被 `aggregate_metrics.py`（`*.json` glob 全量加载，`record_defect` 要求 `verdict` 必填）与 `invalidate_runs.py`（同 glob）消费，混入非标准记录会产生持续告警噪声、被误作废，携带同名字段时还有双口径污染风险。`evaluation/faults/` 包目录与在途 SPEC `add-context-disturbance-layer`（`context_defects.py` / `context_batch.py`）共用，模块无交叠，`__init__.py` 由本 SPEC 提供。

## Risks

- 扰动与 fenix 既有 infra 分类交互复杂 → 先 2 格冒烟，逐类打开
- 代理引入延迟影响 wallclock → 记录代理开销并在指标中扣除
