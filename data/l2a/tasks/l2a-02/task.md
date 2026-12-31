# l2a-02：library 特性任务（humanize）

## 背景

仓库 `https://github.com/python-humanize/humanize.git`（钉扎于 15eb4cc132ed21d5e0135715fc98df3c104604f4）在 **base_commit**
`c470ba3ecd0a36bec0b2c4430ef84da11a6811a0` 状态下缺少一组可观察行为。你的任务：在 base 状态上
实现这些行为，使 hidden 测试全部通过、既有测试零回归。

## 目标行为

由 hidden 测试定义（下列测试在 base 上失败、在 reference_commit 上全部通
过；共 1 条）：

- `test_naturaldate_tz_aware`


## 影响范围（单测反向依赖切片）

- `src/humanize/__init__.py`
- `src/humanize/filesize.py`
- `src/humanize/i18n.py`
- `src/humanize/lists.py`
- `src/humanize/locale/ar/LC_MESSAGES/humanize.po`
- `src/humanize/locale/bn_BD/LC_MESSAGES/humanize.po`
- `src/humanize/locale/ca_ES/LC_MESSAGES/humanize.po`
- `src/humanize/locale/da_DK/LC_MESSAGES/humanize.po`

## 运行说明（判定协议）

1. 判定基址为 base_commit 工作树；
2. 将任务包 `hidden_tests.py` 原样放回 `tests/test_time.py`，
   `p2p_tests.py` 原样放回 `tests/test_number.py`；
3. F2P：`python -m pytest tests/test_time.py -q` 全部通过；
4. P2P：`python -m pytest tests/test_number.py -q` 在实现前后均零回归
   （本任务 P2P 文件在 base↔reference 间逐字节一致）。

## 提交锚点

- base_commit: `c470ba3ecd0a36bec0b2c4430ef84da11a6811a0`
- reference_commit: `85bb7e7288ab9e46d1394ba0fee641bd010b49d5`（特性跨度 4 个提交）
- family: library（operator）

<!-- l2-task-meta
{
  "task_id": "l2a-02",
  "repo": "https://github.com/python-humanize/humanize.git",
  "repo_name": "humanize",
  "ref": "HEAD",
  "pinned_commit": "15eb4cc132ed21d5e0135715fc98df3c104604f4",
  "base_commit": "c470ba3ecd0a36bec0b2c4430ef84da11a6811a0",
  "reference_commit": "85bb7e7288ab9e46d1394ba0fee641bd010b49d5",
  "span_commits": 4,
  "hidden_test_path": "tests/test_time.py",
  "p2p_test_path": "tests/test_number.py",
  "hidden_test_count": 1,
  "p2p_test_count": 219,
  "hidden_test_ids": [],
  "added_tests": [
    "test_naturaldate_tz_aware"
  ],
  "slice_files": [
    "src/humanize/__init__.py",
    "src/humanize/filesize.py",
    "src/humanize/i18n.py",
    "src/humanize/lists.py",
    "src/humanize/locale/ar/LC_MESSAGES/humanize.po",
    "src/humanize/locale/bn_BD/LC_MESSAGES/humanize.po",
    "src/humanize/locale/ca_ES/LC_MESSAGES/humanize.po",
    "src/humanize/locale/da_DK/LC_MESSAGES/humanize.po",
    "src/humanize/locale/de_DE/LC_MESSAGES/humanize.po",
    "src/humanize/locale/el_GR/LC_MESSAGES/humanize.po",
    "src/humanize/locale/eo/LC_MESSAGES/humanize.po",
    "src/humanize/locale/es_ES/LC_MESSAGES/humanize.po",
    "src/humanize/locale/eu/LC_MESSAGES/humanize.po",
    "src/humanize/locale/fa_IR/LC_MESSAGES/humanize.po",
    "src/humanize/locale/fi_FI/LC_MESSAGES/humanize.po",
    "src/humanize/locale/fr_FR/LC_MESSAGES/humanize.po",
    "src/humanize/locale/he_IL/LC_MESSAGES/humanize.po",
    "src/humanize/locale/hu_HU/LC_MESSAGES/humanize.po",
    "src/humanize/locale/id_ID/LC_MESSAGES/humanize.po",
    "src/humanize/locale/it_IT/LC_MESSAGES/humanize.po",
    "src/humanize/locale/ja_JP/LC_MESSAGES/humanize.po",
    "src/humanize/locale/ko_KR/LC_MESSAGES/humanize.po",
    "src/humanize/locale/lv/LC_MESSAGES/humanize.po",
    "src/humanize/locale/nb/LC_MESSAGES/humanize.po",
    "src/humanize/locale/nl_NL/LC_MESSAGES/humanize.po",
    "src/humanize/locale/pl_PL/LC_MESSAGES/humanize.po",
    "src/humanize/locale/pt_BR/LC_MESSAGES/humanize.po",
    "src/humanize/locale/pt_PT/LC_MESSAGES/humanize.po",
    "src/humanize/locale/ru_RU/LC_MESSAGES/humanize.po",
    "src/humanize/locale/sk_SK/LC_MESSAGES/humanize.po",
    "src/humanize/locale/sl_SI/LC_MESSAGES/humanize.po",
    "src/humanize/locale/sv_SE/LC_MESSAGES/humanize.po",
    "src/humanize/locale/tlh/LC_MESSAGES/humanize.po",
    "src/humanize/locale/tr_TR/LC_MESSAGES/humanize.po",
    "src/humanize/locale/uk_UA/LC_MESSAGES/humanize.po",
    "src/humanize/locale/uz/LC_MESSAGES/humanize.po",
    "src/humanize/locale/vi_VN/LC_MESSAGES/humanize.po",
    "src/humanize/locale/zh_CN/LC_MESSAGES/humanize.po",
    "src/humanize/locale/zh_HK/LC_MESSAGES/humanize.po",
    "src/humanize/number.py",
    "src/humanize/py.typed",
    "src/humanize/time.py"
  ],
  "family": "library",
  "family_source": "operator",
  "difficulty": "easy",
  "derived_at": "2026-12-31T07:54:36Z",
  "deriver": "evaluation/l2_derive.py"
}
-->
