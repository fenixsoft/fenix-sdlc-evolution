# Fenix production data snapshot (2026-12-31T03:45:51.796487+00:00)

Source: `/root/fenix-harness` (read-only). Regenerate: `python3 docs/research/data/collect_fenix_data.py`

## Git
- 13122 commits, 2026-08-16 → 2026-12-31; `[fenix]`-tagged: 7074 (53.9%); implementer merges: 1271

## Archive (629 SPECs)
- n=629; evo-*=215; by archive month: {'2026-09': 313, '2026-10': 155, '2026-11': 101, '2026-12': 46}
- created→archived calendar days: {'n': 615, 'min': 0, 'p50': 7.0, 'p90': 21.0, 'max': 80, 'mean': 9.401626016260163}; ≤1 day: 3
- tasks per SPEC: {'n': 629, 'min': 0, 'p50': 9.0, 'p90': 22.0, 'max': 56, 'mean': 11.486486486486486}; spec files per SPEC: {'n': 629, 'min': 0, 'p50': 1.0, 'p90': 3.0, 'max': 7, 'mean': 1.3370429252782194}
- name prefixes: [('evo', 215), ('add', 201), ('fix', 157), ('improve', 11), ('v2', 11), ('refactor', 9), ('verify', 4), ('redesign', 3), ('remove', 2), ('move', 2), ('integrate', 1), ('run', 1)]

## STATE.md pushed SPECs (recent window)
- n=49 created ['2026-11-27T08:52:54.025141+00:00', '2026-12-21T08:42:02.771007+00:00']
- total_duration (s): {'n': 49, 'min': 333, 'p50': 1691.0, 'p90': 6826.600000000004, 'max': 63554, 'mean': 4481.326530612245}
- impl runs: {1: 39, 2: 7, 0: 2, 3: 1}
- tokens in+out: {'n': 49, 'min': 1119212, 'p50': 11120755.0, 'p90': 63711830.600000046, 'max': 98737033, 'mean': 24109883.44897959}; cache read: {'n': 49, 'min': 1006720, 'p50': 10895360.0, 'p90': 62461248.000000045, 'max': 97536256, 'mean': 23549463.51020408}; out: {'n': 49, 'min': 12760, 'p50': 76863.0, 'p90': 303318.2000000002, 'max': 563875, 'mean': 131777.4081632653}; total: 1,181,384,289
- review rejections: {0: 49}

## Alerts
- n=150; severity: [('major', 59), ('info', 58), ('warning', 25), ('critical', 8)]
- signal types: [('maintree_stray_wip_stale', 44), ('stale_code', 38), ('run_stall_budget_warning', 20), ('maintree_untracked_stray_first_sight', 19), ('mergeback_wip_overlap', 6), ('blocked_stuck', 6), ('inconclusive_loop', 5), ('mergeback_wip_defer_stuck', 3), ('token_budget', 3), ('knowledge_distill_retry_stale', 1), ('maintree_untracked_stray_stale', 1), ('code_review_coverage_gap', 1), ('code_fix_batch_discarded', 1), ('self_review_phantom_failure', 1), ('review_429_storm', 1)]

## Runs archive
- 360 runs; kinds: [('code', 47), ('evo', 34), ('review-2026', 14), ('planner-judge-add-integration-verify', 8), ('admin-evo-add-adjudication-choice-coverage-and-stale', 5), ('planner-judge-expand-help-docs-coverage-ux', 5), ('admin-fenix', 4), ('impl-expand-help-docs-coverage-ux', 4), ('planner-judge-fix-dashboard-page-load-performance', 4), ('planner-judge-restructure-help-docs-ia', 4)]

## Knowledge
- pages=613 domains=31 lines=15926 ADR=418 inbox done/pending=107/5 log lines=393

## Evolution
- {'evo_archived': 215, 'evolution_commits': 262, 'self_review_commits': 224, 'knowledge_log_commits': 821}; todo sections: {'2026-11-02': 1, '2026-11-03': 3, '2026-11-04': 2, '2026-11-05': 3, '2026-11-06': 3, '2026-11-07': 1, '2026-11-08': 1, '2026-11-09': 1, '2026-11-11': 1, '2026-11-12': 3, '2026-11-13': 1, '2026-11-14': 3, '2026-11-15': 2, '2026-11-16': 2, '2026-11-17': 4, '2026-11-18': 2, '2026-11-19': 2, '2026-11-20': 2, '2026-11-21': 3, '2026-11-22': 3, '2026-11-23': 3, '2026-11-24': 3, '2026-11-25': 1, '2026-11-26': 1, '2026-11-27': 3, '2026-11-28': 1, '2026-11-29': 3, '2026-11-30': 3, '2026-12-01': 3, '2026-12-02': 3, '2026-12-03': 3, '2026-12-04': 1, '2026-12-05': 2, '2026-12-07': 3, '2026-12-08': 3, '2026-12-09': 3, '2026-12-11': 3, '2026-12-12': 3, '2026-12-13': 3, '2026-12-14': 2, '2026-12-15': 3, '2026-12-16': 3, '2026-12-17': 1, '2026-12-18': 3, '2026-12-19': 1, '2026-12-20': 1, '2026-12-21': 3, '2026-12-22': 3, '2026-12-23': 3, '2026-12-24': 2, '2026-12-25': 2, '2026-12-26': 3, '2026-12-27': 3, '2026-12-28': 3, '2026-12-29': 3, '2026-12-30': 3, '2026-12-31': 3}

## Logs (run outcomes by role)
- window ['2026-10-24', '2026-12-31']; lines 108247; verdict keyword lines {'verified': 2256, 'bug-found': 86}
- run outcomes: [('code-fix/success', 346), ('planner-judge/success', 199), ('implementer/success', 135), ('evolution/success', 134), ('planner-plan/success', 118), ('administrator/success', 116), ('fast-track/success', 106), ('self-review/success', 63), ('code-review/success', 59), ('spec-review/success', 48), ('arbiter/success', 32), ('code-fix/error', 29), ('administrator/error', 20), ('repair/success', 17), ('code-review/error', 13), ('planner-plan/cancelled', 7), ('self-review/error', 4), ('evolution/error', 4), ('planner-plan/failure', 4), ('verifier/success', 4), ('implementer/frozen', 2), ('code-review/partial', 2), ('planner-judge/failure', 2), ('arbiter/error', 2)]

## Tests / code
- {'test_files': 558, 'pytest_ini': True}; {'fenixd_py_lines': 8519, 'core_py_files': 260, 'core_py_lines': 307069, 'agent_prompts': 17, 'skills': 11, 'help_docs': 67}
