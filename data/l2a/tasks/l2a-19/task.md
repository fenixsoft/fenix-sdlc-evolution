# l2a-19：library 特性任务（tabulate）

## 背景

仓库 `https://github.com/januszewski-tabulate/tabulate.git`（钉扎于 400a3011637a79a43f72f1ace62b7a8cde69bd44）在 **base_commit**
`f972d75a18e05a27b66b8d53767d4b3787a067f3` 状态下缺少一组可观察行为。你的任务：在 base 状态上
实现这些行为，使 hidden 测试全部通过、既有测试零回归。

## 目标行为

由 hidden 测试定义（下列测试在 base 上失败、在 reference_commit 上全部通
过；共 17 条）：

- `test_decimal_alignment_with_padded_thousands_separators`
- `test_jira_and_asciidoc_escaping_preserves_markup`
- `test_jira_unclosed_markup_complete_quickly`
- `test_markup_escaping_preserves_protected_spans`
- `test_markup_formats_escape_pipes`
- `test_mediawiki_escapes_cell_attribute_pipe`
（另有 11 条未列出）

## 影响范围（单测反向依赖切片）

- `tabulate/__init__.py`
- `tabulate/__main__.py`
- `tabulate/cli.py`

## 运行说明（判定协议）

1. 判定基址为 base_commit 工作树；
2. 将任务包 `hidden_tests.py` 原样放回 `test/test_output.py`，
   `p2p_tests.py` 原样放回 `test/test_internal.py`；
3. F2P：`python -m pytest test/test_output.py -q` 全部通过；
4. P2P：`python -m pytest test/test_internal.py -q` 在实现前后均零回归
   （本任务 P2P 文件在 base↔reference 间逐字节一致）。

## 提交锚点

- base_commit: `f972d75a18e05a27b66b8d53767d4b3787a067f3`
- reference_commit: `4e68cc3f6fb275bfd658c9f589e1060c51384564`（特性跨度 6 个提交）
- family: library（operator）

<!-- l2-task-meta
{
  "task_id": "l2a-19",
  "repo": "https://github.com/januszewski-tabulate/tabulate.git",
  "repo_name": "tabulate",
  "ref": "HEAD",
  "pinned_commit": "400a3011637a79a43f72f1ace62b7a8cde69bd44",
  "base_commit": "f972d75a18e05a27b66b8d53767d4b3787a067f3",
  "reference_commit": "4e68cc3f6fb275bfd658c9f589e1060c51384564",
  "span_commits": 6,
  "hidden_test_path": "test/test_output.py",
  "p2p_test_path": "test/test_internal.py",
  "hidden_test_count": 17,
  "p2p_test_count": 57,
  "hidden_test_ids": [],
  "added_tests": [
    "test_decimal_alignment_with_padded_thousands_separators",
    "test_jira_and_asciidoc_escaping_preserves_markup",
    "test_jira_unclosed_markup_complete_quickly",
    "test_markup_escaping_preserves_protected_spans",
    "test_markup_formats_escape_pipes",
    "test_mediawiki_escapes_cell_attribute_pipe",
    "test_mediawiki_escapes_only_header_bang_runs",
    "test_mediawiki_escapes_only_outer_pipes_around_nested_spans",
    "test_mediawiki_escapes_separator_runs_inside_links",
    "test_mediawiki_handles_unclosed_and_unopened_brackets",
    "test_mediawiki_unclosed_brackets_complete_quickly",
    "test_moinmoin_escapes_every_pipe_in_a_run",
    "test_padded_number_alignment_does_not_change_type_detection",
    "test_preserve_whitespace_keeps_table_borders_aligned",
    "test_pretty_disabled_alignment_with_colalign",
    "test_separating_line_spans_table_width",
    "test_textile_does_not_treat_email_addresses_as_code"
  ],
  "slice_files": [
    "tabulate/__init__.py",
    "tabulate/__main__.py",
    "tabulate/cli.py"
  ],
  "family": "library",
  "family_source": "operator",
  "difficulty": "medium",
  "derived_at": "2026-12-31T08:41:52Z",
  "deriver": "evaluation/l2_derive.py"
}
-->
