## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 fast-track；依赖：add-bare-agent-control-arm。执行时机：立即。

## Goals

- 幂等、fail-open、零网络依赖

## Decisions

- D1 默认 file store（sqlite），`--tracking-uri` 可改
- D2 任何异常只记 WARNING，不影响批次

## Risks

- metrics 含 null → MLflow 不接受 None，跳过并记录 skipped 列表
