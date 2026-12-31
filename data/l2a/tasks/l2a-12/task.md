# l2a-12：library 特性任务（markdown-it-py）

## 背景

仓库 `https://github.com/executablebooks/markdown-it-py.git`（钉扎于 3c409fad741517a879624ac768e5c3ef6374929d）在 **base_commit**
`5cecc0985cefad741ee917e162af86a13561b444` 状态下缺少一组可观察行为。你的任务：在 base 状态上
实现这些行为，使 hidden 测试全部通过、既有测试零回归。

## 目标行为

由 hidden 测试定义（下列测试在 base 上失败、在 reference_commit 上全部通
过；共 27 条）：

- `test_oversized_label_does_not_create_duplicate_reference`
- `test_reference_label_codepoint_limit`
- `test_reference_label_limit_in_containers`
- `test_reference_label_limit_upstream`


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
2. 将任务包 `hidden_tests.py` 原样放回 `tests/test_port/test_reference_labels.py`，
   `p2p_tests.py` 原样放回 `tests/test_port/test_fixtures.py`；
3. F2P：`python -m pytest tests/test_port/test_reference_labels.py -q` 全部通过；
4. P2P：`python -m pytest tests/test_port/test_fixtures.py -q` 在实现前后均零回归
   （本任务 P2P 文件在 base↔reference 间逐字节一致）。

## 提交锚点

- base_commit: `5cecc0985cefad741ee917e162af86a13561b444`
- reference_commit: `3c409fad741517a879624ac768e5c3ef6374929d`（特性跨度 12 个提交）
- family: library（operator）

<!-- l2-task-meta
{
  "task_id": "l2a-12",
  "repo": "https://github.com/executablebooks/markdown-it-py.git",
  "repo_name": "markdown-it-py",
  "ref": "HEAD",
  "pinned_commit": "3c409fad741517a879624ac768e5c3ef6374929d",
  "base_commit": "5cecc0985cefad741ee917e162af86a13561b444",
  "reference_commit": "3c409fad741517a879624ac768e5c3ef6374929d",
  "span_commits": 12,
  "hidden_test_path": "tests/test_port/test_reference_labels.py",
  "p2p_test_path": "tests/test_port/test_fixtures.py",
  "hidden_test_count": 27,
  "p2p_test_count": 286,
  "hidden_test_ids": [
    "tests/test_port/test_reference_labels.py::test_reference_label_codepoint_limit[ascii-999]",
    "tests/test_port/test_reference_labels.py::test_reference_label_codepoint_limit[ascii-1000]",
    "tests/test_port/test_reference_labels.py::test_reference_label_codepoint_limit[astral-999]",
    "tests/test_port/test_reference_labels.py::test_reference_label_codepoint_limit[astral-1000]",
    "tests/test_port/test_reference_labels.py::test_reference_label_codepoint_limit[casefold-999]",
    "tests/test_port/test_reference_labels.py::test_reference_label_codepoint_limit[casefold-1000]",
    "tests/test_port/test_reference_labels.py::test_reference_label_codepoint_limit[escaped-999]",
    "tests/test_port/test_reference_labels.py::test_reference_label_codepoint_limit[escaped-1000]",
    "tests/test_port/test_reference_labels.py::test_reference_label_codepoint_limit[multiline-999]",
    "tests/test_port/test_reference_labels.py::test_reference_label_codepoint_limit[multiline-1000]",
    "tests/test_port/test_reference_labels.py::test_reference_label_codepoint_limit[whitespace-999]",
    "tests/test_port/test_reference_labels.py::test_reference_label_codepoint_limit[whitespace-1000]",
    "tests/test_port/test_reference_labels.py::test_reference_label_limit_in_containers[999--False]",
    "tests/test_port/test_reference_labels.py::test_reference_label_limit_in_containers[999--True]",
    "tests/test_port/test_reference_labels.py::test_reference_label_limit_in_containers[999-> -False]",
    "tests/test_port/test_reference_labels.py::test_reference_label_limit_in_containers[999-> -True]",
    "tests/test_port/test_reference_labels.py::test_reference_label_limit_in_containers[999-- -False]",
    "tests/test_port/test_reference_labels.py::test_reference_label_limit_in_containers[999-- -True]",
    "tests/test_port/test_reference_labels.py::test_reference_label_limit_in_containers[1000--False]",
    "tests/test_port/test_reference_labels.py::test_reference_label_limit_in_containers[1000--True]",
    "tests/test_port/test_reference_labels.py::test_reference_label_limit_in_containers[1000-> -False]",
    "tests/test_port/test_reference_labels.py::test_reference_label_limit_in_containers[1000-> -True]",
    "tests/test_port/test_reference_labels.py::test_reference_label_limit_in_containers[1000-- -False]",
    "tests/test_port/test_reference_labels.py::test_reference_label_limit_in_containers[1000-- -True]",
    "tests/test_port/test_reference_labels.py::test_oversized_label_does_not_create_duplicate_reference[False]",
    "tests/test_port/test_reference_labels.py::test_oversized_label_does_not_create_duplicate_reference[True]",
    "tests/test_port/test_reference_labels.py::test_reference_label_limit_upstream"
  ],
  "added_tests": [
    "test_oversized_label_does_not_create_duplicate_reference",
    "test_reference_label_codepoint_limit",
    "test_reference_label_limit_in_containers",
    "test_reference_label_limit_upstream"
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
  "derived_at": "2026-12-31T07:57:23Z",
  "deriver": "evaluation/l2_derive.py"
}
-->
