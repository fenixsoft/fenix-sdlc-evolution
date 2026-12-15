# agents_v2a 门禁结果（2026-12-15）

| 门禁 | 结果 |
|---|---|
| 1. `lint_agent_contracts.py --agents-dir v2a/agents` | **PASS**：17 文件 REQUIRED 缺失 0（占位符 / 承重字面量 / JSON 键），ADVISORY（静态短语锁）缺失 0。过程中 linter 曾拦截一次真实丢失（evolution.md 删句带走 `.spec.yaml` 字面量）→ 归还到 title_cn 字段描述处 |
| 2. fenixd 全套件（钉扎检出 worktree @ da737dd95 + 候选 agents，`pytest tests/ -q`，12 分 13 秒） | 12858 用例：**12,105 passed**，16 failed，50 skipped，1 xfailed。16 个失败逐一在 v1（同一检出、未改 agents）复跑：**15 个在 v1 同样失败**（环境性：git 身份未配置 / 进程无 ANTHROPIC env 的车道探针 / node_modules vendored 探测 / dsh smoke 端到端等），**1 个由 v2a 引起**：`tests/test_prompt_harness_notes.py::TestClaudeByteIdentity::test_implementer_md_diff_confined_to_placeholder`（implementer.md 被 `tests/fixtures/harness_claude_snapshot.json` 逐字节锁定）→ 处置：implementer.md 保留 v1 原样（含第 7 行标签），复跑 4 个 prompt 锁测试文件 171/171 过 |
| 3. patch 导出与双向幂等（`evaluation/arms/agents_v2a.patch` @ da737dd95，555 行，13 文件修改 + PROVENANCE.md 新增） | forward=PASS reverse=PASS forward_again=PASS，零残留；sha256 `d87cec2fc0c0baf7d9309c7c9fa3fd97ba8f2fa707cad877f966b42bbf4bde9c` |
| 4. `run_replay.py --check-arm agents_v2a` | PASS（可应用于外科医生检出 da737dd95） |
| 5. evaluation 仓回归套件 `tests/` | 37/37（臂数契约 6→7 同步） |

## 16 个全套件失败项（15 个 v1 即失败，按测试文件）

- tests.test_arbiter_lane_resilience.TestProbeLaneHealth
- tests.test_callsite_arity_guard.TestArityGuardTeeth
- tests.test_code_fix_api_timeout_salvage.TestApiTimeoutSalvageChain
- tests.test_code_fix_api_timeout_salvage.TestSalvageLegacyClaimPath
- tests.test_code_fix_salvage.TestSalvageDiffFidelity
- tests.test_code_fix_salvage.TestSalvageStrandedBatch
- tests.test_declaration_resolution.TestResolveEffectiveDeclaration
- tests.test_dsh_acceptance
- tests.test_impl_code_review_gate.TestOcrReviewWrapper
- tests.test_maintree_stray_wip_sweep.TestClaimDetectionZeroRegression
- tests.test_pm_dispatch.TestPushRefHygiene
- tests.test_prompt_harness_notes.TestClaudeByteIdentity

## 对 v2b 的含义

- implementer.md 的任何改动都需同步更新 `tests/fixtures/harness_claude_snapshot.json`（该快照本为证明 add-dsh-adapter-integration D6 改造逐字节一致，一次性目的已完成；v2b 应决定：快照随模板更新，或改为只比对占位符替换差）。
- 「静态短语锁」（31 处 planner-judge 等）与「字节快照锁」是两种不同性质的测试锚；契约清单 `test_locked_static` 覆盖前者，后者目前只有 implementer.md 一例。
