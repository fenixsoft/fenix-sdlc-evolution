## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 full；依赖：add-eval-observability-report,add-l2-featurebench-derivation,author-l2-greenfield-requirement-cards。执行时机：立即。

## Goals

- 轮换保持规模与分层
- 门 fail-closed

## Decisions

- D1 set.json 入库但只含 ID/哈希，不含任务内容
- D2 回归阈值与噪声带：以协议 §5.3 实测噪声底线（格级 verdict 一致率 5/6、场景保持率组内 SD 0.102）为带宽基准，最小可检效应按设计稿 §6.4（噪声与重复）口径反推；门判定规则随文档任务写入协议
- D3 门报告落 `evaluation/reports/gate/<批次>/`，不写共享 `evaluation/runs/`（该目录被聚合与作废工具按 `*.json` 全量消费，混入门记录会双口径污染；沿 fault gym 私有目录先例）

## Risks

- 池不足 → 报告标 insufficient 并 fail-closed
