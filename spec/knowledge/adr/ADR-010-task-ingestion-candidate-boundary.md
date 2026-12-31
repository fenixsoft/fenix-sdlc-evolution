# ADR-010：评测任务摄入只产候选与人审入集边界

date: 2026-12-31
status: accepted

## Context

评测集必须能低成本长出新任务，否则会被进化循环「吃光」（SWE-bench Live 式活更新需求）。自动摄入管线（add-eval-task-ingestion-pipeline）从 fenixd 归档与 L2-A manifest 两个源头产候选。同时评测工具链反复面对「评测数据落在哪里」的边界问题：外部 fenixd 检出、本仓库 data/ 区、spec/knowledge/ 真相源三者职责需要一条长期纪律，防止评测任务内容污染知识真相源。

## Decision

摄入管线职责止于候选清单：只产 `data/l1/l1_candidates.json` 候选（含时代风险与退役标记），候选入集一律走人工审阅，后续 SPEC 不得实现自动入集。外部 fenixd 检出全程只读（沿用 `evaluation/backfill_archive.py` 纪律）；候选与摘要只落本仓库 `data/l1/` 与 `evaluation/reports/ingestion/`；评测任务内容永不写入 `spec/knowledge/` 与 `_inbox/`（污染防火墙）。

## Consequences

- 评测集增长保底有人审质量门，摄入侧可以大胆自动化而不引入坏任务。
- 入集吞吐受人工审阅限制，须靠候选侧 era_flags 与退役标记降低人审成本。
- 后续任何评测工具 SPEC 均继承「外部检出只读 + 污染防火墙」约束；违反即破坏知识真相源的可信边界。
- 退役条目版本化保留在清单中不删除，清单只增不删，去留由人工审阅定夺。
