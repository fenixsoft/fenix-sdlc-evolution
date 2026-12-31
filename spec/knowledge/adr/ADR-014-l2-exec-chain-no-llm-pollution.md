# ADR-014：L2 卡执行链路防 LLM 污染

date: 2026-12-31
status: accepted

## Context

L2 绿地需求卡要评的是 fenix 从一张卡端到端实现的能力。执行链路上有两处
容易引入被测系统之外的噪声：任务准备端（卡 → SPEC 四件套的转换）若由
LLM 起草，转换质量本身成为变量，且两次运行的任务面不可复现；判定端若
读 fenix 自述或 harness 侧产出，尺子被被测方污染。两臂可比性
（fenix 与 bare_agent 同卡同 schema）也要求准备端输出对两臂完全一致。

## Decision

L2 卡执行链路上，被测 fenix 之外的环节一律不得引入 LLM 或主观输入：
任务准备端 SPEC 四件套由卡确定性生成（卡 spec.md 原文入
specs/<capability>/spec.md，tasks 由 REQ 列表生成编号分组，经
`fenix_spec.py new` + 模板填充）；判定端只用 l2b_validate 的隐藏 /
NFR 测试（`status_source = l2b_validate`），不读 fenix 自述。

## Consequences

- 执行链路可复现：同一张卡任意时刻重跑，进入 fenix 的任务输入一致，
  两臂拿到的任务面一致。
- 四件套质量受模板上限约束：proposal / design / tasks 为模板化产物，
  不如人工起草的 SPEC 精细——这是测量干净的代价，由卡的 spec.md
  本身承载全部需求信息来补偿。
- 判定面收敛为黑盒测试：只测隐藏功能与 NFR 两面，fenix 的过程产物
  （rounds、tokens 等）进记录但不参与 verdict。
