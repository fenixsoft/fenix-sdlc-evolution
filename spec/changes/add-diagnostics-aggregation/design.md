## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 full；依赖：add-metrics-v3-outcome-product-layers。执行时机：立即。

## Goals

- 诊断字段全部可从既有记录算出或为 null
- 阶段 token 之和 = 总 token

## Decisions

- D1 oracle 分类先三档（弱：仅存在性/状态码；中：含具体期望文本；强：json_path+expected / file_content / 多断言组合）
- D2 组件成本依赖 usage 事件粒度，缺则 null

## Risks

- run jsonl 格式随 CLI 版本变化 → 契约测试钉住字段路径
