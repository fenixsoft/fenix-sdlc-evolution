# PROVENANCE — agents/*.md 出处便签（agents_v2a 移出）

> 本文件不进任何 agent 的提示词。记录 v2a 从模板括号组里移出的 SPEC 名标签，供人类溯源。
> 规则：括号组内 kebab-case SPEC 标签被移出；组内其余文字（强制 / 违反 = … / 节选说明）原位保留；
> 整组只剩标签/节号/「…实证」注记的，整组删除。事故叙述、日期、评审哈希未处理（v2b 范围）。
> **例外**：implementer.md 被 `tests/fixtures/harness_claude_snapshot.json` 逐字节锁定（test_prompt_harness_notes.py），
> 其第 7 行标签 `（fix-run-hang-amplification 3.3）` 在 v2a 保留原样——改动 implementer.md 须同步更新该快照（v2b 决策）。

| 文件 | 行 | 标签 | 原括号组 | 替换为 |
|---|---|---|---|---|
| administrator.md | 65 | add-test-regression-tab | （add-test-regression-tab） | （删除） |
| administrator.md | 120 | add-human-adjudication-choices | （add-human-adjudication-choices） | （删除） |
| administrator.md | 127 | fix-admin-choice-payload-and-scenario-pairing | （fix-admin-choice-payload-and-scenario-pairing） | （删除） |
| administrator.md | 127 | add-merged-branch-gc | （2026-10-28 add-merged-branch-gc 停车事故实证） | （2026-10-28 停车事故实证） |
| administrator.md | 129 | add-escalation-chain-admin-arbiter | （add-escalation-chain-admin-arbiter） | （删除） |
| administrator.md | 147 | evo-recurring-stray-remediation | （evo-recurring-stray-remediation） | （删除） |
| arbiter.md | 23 | add-escalation-chain-admin-arbiter | （add-escalation-chain-admin-arbiter 3.1） | （删除） |
| arbiter.md | 41 | add-escalation-chain-admin-arbiter | （add-escalation-chain-admin-arbiter 3.2） | （删除） |
| code-fix.md | 62 | evo-add-code-review-429-fanout-throttle | （evo-add-code-review-429-fanout-throttle，违反 = 该组失败重做） | （违反 = 该组失败重做） |
| code-review.md | 3 | add-code-review-agent-and-quality-tab | （add-code-review-agent-and-quality-tab） | （删除） |
| code-review.md | 36 | evo-code-review-writeoff-coverage-enforcement | （evo-code-review-writeoff-coverage-enforcement 1.3，违反 = 覆盖缺口不可对账） | （违反 = 覆盖缺口不可对账） |
| code-review.md | 38 | add-code-review-sharded-out | （分片直写，add-code-review-sharded-out） | （分片直写） |
| code-review.md | 41 | add-code-review-concurrency-and-429-resilience | （add-code-review-concurrency-and-429-resilience，违反 = run 判失败） | （违反 = run 判失败） |
| code-review.md | 42 | evo-add-code-review-429-fanout-throttle | （evo-add-code-review-429-fanout-throttle，违反 = run 判失败） | （违反 = run 判失败） |
| code-review.md | 43 | evo-code-review-subagent-429-throttle | （evo-code-review-subagent-429-throttle，账户级限流记忆与止损） | （账户级限流记忆与止损） |
| evolution.md | 64 | add-spec-chinese-title | （SPEC 展示名，add-spec-chinese-title；可选但 MUST 提供——缺失/非法时落盘不含 title 行，列表只剩英文名。纯展示用途，id/name 关系：英文名 = id 一切寻址排序，中文标题 = name 纯展示。禁易碎 YAML：纯文本 plain scalar，MUST NOT 以引号开头、MUST NOT 含半角冒号或 # ） | （SPEC 展示名；可选但 MUST 提供——缺失/非法时落盘不含 title 行，列表只剩英文名。纯展示用途，id/name 关系：英文名 = id 一切寻址排序，中文标题 = name 纯展示。禁易碎 YAML：纯文本 plain scalar，MUST NOT 以引号开头、MUST NOT 含半角冒号或 #） |
| fast-track.md | 86 | add-interaction-contract-and-per-assert-triage | （interaction-contract，强制，add-interaction-contract-and-per-assert-triage） | （interaction-contract，强制） |
| planner-judge.md | 66 | evo-env-attribution-evidence-gate | （强制，evo-env-attribution-evidence-gate） | （强制） |
| planner-judge.md | 93 | evo-env-attribution-evidence-gate | （evo-env-attribution-evidence-gate） | （删除） |
| planner-judge.md | 98 | add-interaction-contract-and-per-assert-triage | （强制，add-interaction-contract-and-per-assert-triage） | （强制） |
| planner-judge.md | 110 | fix-verdict-dedup-resynthesis | （fix-verdict-dedup-resynthesis，强制，≤10 行） | （强制，≤10 行） |
| planner-judge.md | 115 | add-judge-incremental-attribution | （add-judge-incremental-attribution，强制） | （强制） |
| planner-plan.md | 107 | add-verify-multi-kind-runner | （add-verify-multi-kind-runner） | （删除） |
| planner-plan.md | 137 | fix-mobile-touch-disclosure | （fix-mobile-touch-disclosure 轮 admin 实证） | （删除） |
| planner-plan.md | 144 | add-alert-self-heal-marking add-alerts-archive-and-overview-cache | （add-alert-self-heal-marking / add-alerts-archive-and-overview-cache 事故形态，禁止） | （事故形态，禁止） |
| self-review.md | 1 | add-daily-self-review | （add-daily-self-review） | （删除） |
| spec-review.md | 7 | fix-agent-lane-efficiency | （fix-agent-lane-efficiency） | （删除） |
| spec-review.md | 8 | fix-agent-lane-efficiency | （fix-agent-lane-efficiency） | （删除） |
