# l2a-20：library 特性任务（tabulate）

## 背景

仓库 `https://github.com/januszewski-tabulate/tabulate.git`（钉扎于 400a3011637a79a43f72f1ace62b7a8cde69bd44）在 **base_commit**
`0d13c8d20f71ad92c1e4a2afb8ef33feb1549ab4` 状态下缺少一组可观察行为。你的任务：在 base 状态上
实现这些行为，使 hidden 测试全部通过、既有测试零回归。

## 目标行为

由 hidden 测试定义（下列测试在 base 上失败、在 reference_commit 上全部通
过；共 10 条）：

- `test_osc8_close_matches_opening_terminator`
- `test_osc8_sequences_are_independent`
- `test_wrap_bel_osc8_link_end_to_end`
- `test_wrap_colored_osc8_link_text`
- `test_wrap_osc0_does_not_block_wrapping`
- `test_wrap_osc8_hyphenated_url`
（另有 4 条未列出）

## 影响范围（单测反向依赖切片）

- `tabulate/__init__.py`
- `tabulate/__main__.py`
- `tabulate/cli.py`

## 运行说明（判定协议）

1. 判定基址为 base_commit 工作树；
2. 将任务包 `hidden_tests.py` 原样放回 `test/test_textwrapper.py`，
   `p2p_tests.py` 原样放回 `test/test_internal.py`；
3. F2P：`python -m pytest test/test_textwrapper.py -q` 全部通过；
4. P2P：`python -m pytest test/test_internal.py -q` 在实现前后均零回归
   （本任务 P2P 文件在 base↔reference 间逐字节一致）。

## 提交锚点

- base_commit: `0d13c8d20f71ad92c1e4a2afb8ef33feb1549ab4`
- reference_commit: `6c879aff173898c416e1439ed30553bdc9510ce7`（特性跨度 6 个提交）
- family: library（operator）

<!-- l2-task-meta
{
  "task_id": "l2a-20",
  "repo": "https://github.com/januszewski-tabulate/tabulate.git",
  "repo_name": "tabulate",
  "ref": "HEAD",
  "pinned_commit": "400a3011637a79a43f72f1ace62b7a8cde69bd44",
  "base_commit": "0d13c8d20f71ad92c1e4a2afb8ef33feb1549ab4",
  "reference_commit": "6c879aff173898c416e1439ed30553bdc9510ce7",
  "span_commits": 6,
  "hidden_test_path": "test/test_textwrapper.py",
  "p2p_test_path": "test/test_internal.py",
  "hidden_test_count": 10,
  "p2p_test_count": 57,
  "hidden_test_ids": [],
  "added_tests": [
    "test_osc8_close_matches_opening_terminator",
    "test_osc8_sequences_are_independent",
    "test_wrap_bel_osc8_link_end_to_end",
    "test_wrap_colored_osc8_link_text",
    "test_wrap_osc0_does_not_block_wrapping",
    "test_wrap_osc8_hyphenated_url",
    "test_wrap_osc8_link_text",
    "test_wrap_unterminated_osc8_does_not_block_wrapping",
    "test_wrap_unterminated_osc8_many_words_completes",
    "test_wrap_wide_char_respects_remaining_width"
  ],
  "slice_files": [
    "tabulate/__init__.py",
    "tabulate/__main__.py",
    "tabulate/cli.py"
  ],
  "family": "library",
  "family_source": "operator",
  "difficulty": "medium",
  "derived_at": "2026-12-31T08:42:04Z",
  "deriver": "evaluation/l2_derive.py"
}
-->
