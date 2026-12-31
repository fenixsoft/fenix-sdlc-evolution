# l2a-16：library 特性任务（markdown-it-py）

## 背景

仓库 `https://github.com/executablebooks/markdown-it-py.git`（钉扎于 3c409fad741517a879624ac768e5c3ef6374929d）在 **base_commit**
`5cecc0985cefad741ee917e162af86a13561b444` 状态下缺少一组可观察行为。你的任务：在 base 状态上
实现这些行为，使 hidden 测试全部通过、既有测试零回归。

## 目标行为

由 hidden 测试定义（下列测试在 base 上失败、在 reference_commit 上全部通
过；共 37 条）：

- `test_leading_utf8_bom`
- `test_redirected_stdin_strips_a_leading_bom`


## 影响范围（单测反向依赖切片）

- `markdown_it/__init__.py`
- `markdown_it/_compat.py`
- `markdown_it/_punycode.py`
- `markdown_it/cli/__init__.py`
- `markdown_it/cli/parse.py`
- `markdown_it/common/__init__.py`
- `markdown_it/common/entities.py`
- `markdown_it/common/html_blocks.py`

## 运行说明（判定协议）

1. 判定基址为 base_commit 工作树；
2. 将任务包 `hidden_tests.py` 原样放回 `tests/test_cli.py`，
   `p2p_tests.py` 原样放回 `tests/test_api/test_make_fence_rule.py`；
3. F2P：`python -m pytest tests/test_cli.py -q` 全部通过；
4. P2P：`python -m pytest tests/test_api/test_make_fence_rule.py -q` 在实现前后均零回归
   （本任务 P2P 文件在 base↔reference 间逐字节一致）。

## 提交锚点

- base_commit: `5cecc0985cefad741ee917e162af86a13561b444`
- reference_commit: `3c409fad741517a879624ac768e5c3ef6374929d`（特性跨度 12 个提交）
- family: library（operator）

<!-- l2-task-meta
{
  "task_id": "l2a-16",
  "repo": "https://github.com/executablebooks/markdown-it-py.git",
  "repo_name": "markdown-it-py",
  "ref": "HEAD",
  "pinned_commit": "3c409fad741517a879624ac768e5c3ef6374929d",
  "base_commit": "5cecc0985cefad741ee917e162af86a13561b444",
  "reference_commit": "3c409fad741517a879624ac768e5c3ef6374929d",
  "span_commits": 12,
  "hidden_test_path": "tests/test_cli.py",
  "p2p_test_path": "tests/test_api/test_make_fence_rule.py",
  "hidden_test_count": 37,
  "p2p_test_count": 21,
  "hidden_test_ids": [
    "tests/test_cli.py::test_parse",
    "tests/test_cli.py::test_parse_fail",
    "tests/test_cli.py::test_non_utf8",
    "tests/test_cli.py::test_print_heading",
    "tests/test_cli.py::test_print_heading_eof_keys[win32-Ctrl-Z then Enter]",
    "tests/test_cli.py::test_print_heading_eof_keys[linux-Ctrl-D]",
    "tests/test_cli.py::test_print_heading_eof_keys[darwin-Ctrl-D]",
    "tests/test_cli.py::test_print_heading_eof_keys[cygwin-Ctrl-D]",
    "tests/test_cli.py::test_help_eof_keys[win32-Ctrl-Z then Enter]",
    "tests/test_cli.py::test_help_eof_keys[linux-Ctrl-D]",
    "tests/test_cli.py::test_help_eof_keys[darwin-Ctrl-D]",
    "tests/test_cli.py::test_help_eof_keys[cygwin-Ctrl-D]",
    "tests/test_cli.py::test_interactive",
    "tests/test_cli.py::test_main_no_args_is_interactive",
    "tests/test_cli.py::test_parse_output",
    "tests/test_cli.py::test_stdin",
    "tests/test_cli.py::test_redirected_stdout_gets_utf8",
    "tests/test_cli.py::test_redirected_stdin_is_read_as_utf8",
    "tests/test_cli.py::test_redirected_stdin_ignores_undecodable_bytes",
    "tests/test_cli.py::test_redirected_stdout_keeps_pythonioencoding",
    "tests/test_cli.py::test_leading_utf8_bom[file-one-bom]",
    "tests/test_cli.py::test_leading_utf8_bom[file-two-boms]",
    "tests/test_cli.py::test_leading_utf8_bom[stdin-one-bom]",
    "tests/test_cli.py::test_leading_utf8_bom[stdin-two-boms]",
    "tests/test_cli.py::test_redirected_stdin_strips_a_leading_bom",
    "tests/test_cli.py::test_multiple_files",
    "tests/test_cli.py::test_interactive_render",
    "tests/test_cli.py::test_interactive_hard_line_break",
    "tests/test_cli.py::test_tables[False-files]",
    "tests/test_cli.py::test_tables[False-stdin]",
    "tests/test_cli.py::test_tables[False-interactive]",
    "tests/test_cli.py::test_tables[True-files]",
    "tests/test_cli.py::test_tables[True-stdin]",
    "tests/test_cli.py::test_tables[True-interactive]",
    "tests/test_cli.py::test_helpers_preserve_falsey_parser[stdin]",
    "tests/test_cli.py::test_helpers_preserve_falsey_parser[file]",
    "tests/test_cli.py::test_helpers_preserve_falsey_parser[interactive]"
  ],
  "added_tests": [
    "test_leading_utf8_bom",
    "test_redirected_stdin_strips_a_leading_bom"
  ],
  "slice_files": [
    "markdown_it/__init__.py",
    "markdown_it/_compat.py",
    "markdown_it/_punycode.py",
    "markdown_it/cli/__init__.py",
    "markdown_it/cli/parse.py",
    "markdown_it/common/__init__.py",
    "markdown_it/common/entities.py",
    "markdown_it/common/html_blocks.py",
    "markdown_it/common/html_re.py",
    "markdown_it/common/normalize_url.py",
    "markdown_it/common/utils.py",
    "markdown_it/helpers/__init__.py",
    "markdown_it/helpers/parse_link_destination.py",
    "markdown_it/helpers/parse_link_label.py",
    "markdown_it/helpers/parse_link_title.py",
    "markdown_it/main.py",
    "markdown_it/parser_block.py",
    "markdown_it/parser_core.py",
    "markdown_it/parser_inline.py",
    "markdown_it/port.yaml",
    "markdown_it/presets/__init__.py",
    "markdown_it/presets/commonmark.py",
    "markdown_it/presets/default.py",
    "markdown_it/presets/zero.py",
    "markdown_it/py.typed",
    "markdown_it/renderer.py",
    "markdown_it/ruler.py",
    "markdown_it/rules_block/__init__.py",
    "markdown_it/rules_block/blockquote.py",
    "markdown_it/rules_block/code.py",
    "markdown_it/rules_block/fence.py",
    "markdown_it/rules_block/heading.py",
    "markdown_it/rules_block/hr.py",
    "markdown_it/rules_block/html_block.py",
    "markdown_it/rules_block/lheading.py",
    "markdown_it/rules_block/list.py",
    "markdown_it/rules_block/paragraph.py",
    "markdown_it/rules_block/reference.py",
    "markdown_it/rules_block/state_block.py",
    "markdown_it/rules_block/table.py",
    "markdown_it/rules_core/__init__.py",
    "markdown_it/rules_core/block.py",
    "markdown_it/rules_core/inline.py",
    "markdown_it/rules_core/linkify.py",
    "markdown_it/rules_core/normalize.py",
    "markdown_it/rules_core/replacements.py",
    "markdown_it/rules_core/smartquotes.py",
    "markdown_it/rules_core/state_core.py",
    "markdown_it/rules_core/text_join.py",
    "markdown_it/rules_inline/__init__.py",
    "markdown_it/rules_inline/autolink.py",
    "markdown_it/rules_inline/backticks.py",
    "markdown_it/rules_inline/balance_pairs.py",
    "markdown_it/rules_inline/emphasis.py",
    "markdown_it/rules_inline/entity.py",
    "markdown_it/rules_inline/escape.py",
    "markdown_it/rules_inline/fragments_join.py",
    "markdown_it/rules_inline/html_inline.py",
    "markdown_it/rules_inline/image.py",
    "markdown_it/rules_inline/link.py",
    "markdown_it/rules_inline/linkify.py",
    "markdown_it/rules_inline/newline.py",
    "markdown_it/rules_inline/state_inline.py",
    "markdown_it/rules_inline/strikethrough.py",
    "markdown_it/rules_inline/text.py",
    "markdown_it/token.py",
    "markdown_it/tree.py",
    "markdown_it/utils.py"
  ],
  "family": "library",
  "family_source": "operator",
  "difficulty": "hard",
  "derived_at": "2026-12-31T07:57:33Z",
  "deriver": "evaluation/l2_derive.py"
}
-->
