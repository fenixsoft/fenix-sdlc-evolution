# tests/fixtures/l2_mini_repo/ — 最小可派生仓库 fixture

SPEC: add-l2-featurebench-derivation（T2.2）。供 `tests/test_l2_derive.py`
在 pytest tmp 中组装一个**带真实 git 历史**的最小可派生仓库，驱动
`evaluation/l2_derive.py` 派生与 `evaluation/l2_validate.py` 三端验证
（黑盒 CLI 契约，禁触网络与真实上游仓）。

## 内容物（测试文件的种子；迷你仓源码种子内嵌在用例里）

| 文件 | 角色 |
|---|---|
| `test_sample_base.py` | c1 版 `tests/test_sample.py` 种子（仅 normalize 行为，2 测试） |
| `test_sample.py` | c4 终版 `tests/test_sample.py` 种子（6 测试，slugify/table 已补齐） |
| `test_stable.py` | `tests/test_stable.py` 种子（包级冒烟，base↔reference 逐字节一致，P2P 候选） |

## 提交演进表（用例按此组装 git 历史）

| 提交 | 内容 | 触及 |
|---|---|---|
| c1 | README + `l2_mini/`（text.normalize）+ 基础测试 | slice∪T |
| c2 | `l2_mini/text.py` 增加 `slugify`（特性实现一） | slice |
| c3 | `l2_mini/table.py` 新增 `simple_table`（特性实现二） | slice |
| c4 | `tests/test_sample.py` 补齐 slugify/table 行为测试 | T |

派生器识别出的命中段为 **c2..c4**（c2/c3 触及 slice、c4 触及 T，段内 3 提交
≥2，同时满足「触及 slice」与「触及 T」），段 base = c1（段首 c2 的前一提交，
根提交即可检出），reference 向后扫至 HEAD=c4；hidden = c4 终版
test_sample.py（slugify/table 行为测试在 c1 上失败），P2P = test_stable.py
（c1↔c4 逐字节一致），三端自洽 → 派生 1 个任务包。

## 组装方式（tests/test_l2_derive.py::build_mini_repo）

`git init` → 按 c1..c4 顺序落盘 + commit（`user.name/email` 固定为 t/t@t，
保证历史确定性）→ 返回 HEAD sha 供任务包锚点断言。
