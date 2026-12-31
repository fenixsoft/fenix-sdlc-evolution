# L2 路 A 派生报告（data/l2a · 20 任务）

生成：2026-12-31 08:44 UTC ｜ 派生器：`evaluation/l2_derive.py` ｜ 验证器：`evaluation/l2_validate.py` ｜ SPEC：`add-l2-featurebench-derivation`

## 1. 协议摘要

**派生**（FeatureBench 式，从单测沿依赖图反推跨 commit 特性任务）：

1. **克隆钉扎**：上游仓库经本地代理克隆到 `evaluation/sandboxes/l2/_repos/`（gitignored 运行区），钉扎默认分支端点；
2. **基线**：钉扎提交上全量 pytest 计数 + 坏文件名单（候选质量过滤器）；
3. **单测反向切片**：扫近 400 个提交，按测试文件触达面反推依赖切片；
4. **候选探针**：候选段（base, reference）上文件级 F2P 试探，要求自洽（hidden 在 base 失败、reference 全过）；
5. **任务包落盘**：`data/l2a/tasks/<id>/`，每包含实现无关 `task.md`（内嵌 meta 锚点块）、`hidden_tests.py`、`p2p_tests.py`（均自上游原样抽取，不改写）。

**三端验证**（`l2_validate.py`，任一 false 即 invalid 不入 manifest）：

- reference 提交上 hidden 测试全过（F2P）；
- base 提交上 hidden 测试至少一个失败；
- P2P 测试（同模块兄弟文件）在 base 与 reference 两端全过。

## 2. 任务来源

| 仓库（产出） | 任务数 |
|---|---|
| humanize | 8 |
| markdown-it-py | 8 |
| tabulate | 4 |

- 克隆经本地代理（`~/.claude/hooks/ddgs-proxy.json`），源码不入库：仓库只留任务包内的测试与描述（设计稿 D2 风险条款）。
- `dateutil`、`wcwidth` 已克隆未产出（dateutil 钉扎提交基线 303 失败/59 错误，候选全部 not-self-consistent；wcwidth 单文件测试库无可切片段）——如实记录，不伪装。

## 3. 任务清单（20 / 20 valid）

| id | 仓库 | family | 难度 | base | reference | 跨度 | hidden 源文件 | hidden 数 | p2p 数 |
|---|---|---|---|---|---|---|---|---|---|
| l2a-01 | humanize | library | easy | `c470ba3ecd` | `a47a89ea91` | 3 | `tests/test_time.py` | 1 | 219 |
| l2a-02 | humanize | library | easy | `c470ba3ecd` | `85bb7e7288` | 4 | `tests/test_time.py` | 1 | 219 |
| l2a-03 | humanize | library | easy | `c470ba3ecd` | `ad74ae2ea0` | 5 | `tests/test_time.py` | 1 | 219 |
| l2a-04 | humanize | library | easy | `c470ba3ecd` | `aab9daba09` | 6 | `tests/test_time.py` | 1 | 219 |
| l2a-05 | humanize | library | easy | `50a413af6b` | `6d89dfa967` | 3 | `tests/test_number.py` | 0 | 70 |
| l2a-06 | humanize | library | easy | `50a413af6b` | `7bb758f089` | 4 | `tests/test_number.py` | 0 | 347 |
| l2a-07 | humanize | library | easy | `50a413af6b` | `28d61120d5` | 5 | `tests/test_number.py` | 0 | 347 |
| l2a-08 | humanize | library | easy | `50a413af6b` | `906a38cb95` | 6 | `tests/test_number.py` | 0 | 70 |
| l2a-09 | markdown-it-py | library | medium | `5cecc0985c` | `44b9eacc3f` | 11 | `tests/test_port/test_task_block_content.py` | 15 | 286 |
| l2a-10 | markdown-it-py | library | medium | `5cecc0985c` | `3c409fad74` | 12 | `tests/test_port/test_task_block_content.py` | 15 | 286 |
| l2a-11 | markdown-it-py | library | hard | `5cecc0985c` | `44b9eacc3f` | 11 | `tests/test_port/test_reference_labels.py` | 27 | 286 |
| l2a-12 | markdown-it-py | library | hard | `5cecc0985c` | `3c409fad74` | 12 | `tests/test_port/test_reference_labels.py` | 27 | 286 |
| l2a-13 | markdown-it-py | library | hard | `5cecc0985c` | `44b9eacc3f` | 11 | `tests/test_port/test_misc.py` | 34 | 286 |
| l2a-14 | markdown-it-py | library | hard | `5cecc0985c` | `3c409fad74` | 12 | `tests/test_port/test_misc.py` | 34 | 286 |
| l2a-15 | markdown-it-py | library | hard | `5cecc0985c` | `44b9eacc3f` | 11 | `tests/test_cli.py` | 37 | 21 |
| l2a-16 | markdown-it-py | library | hard | `5cecc0985c` | `3c409fad74` | 12 | `tests/test_cli.py` | 37 | 21 |
| l2a-17 | tabulate | library | medium | `f972d75a18` | `03c55feaf5` | 4 | `test/test_output.py` | 17 | 57 |
| l2a-18 | tabulate | library | medium | `f972d75a18` | `097520a703` | 5 | `test/test_output.py` | 17 | 57 |
| l2a-19 | tabulate | library | medium | `f972d75a18` | `4e68cc3f6f` | 6 | `test/test_output.py` | 17 | 57 |
| l2a-20 | tabulate | library | medium | `0d13c8d20f` | `6c879aff17` | 6 | `test/test_textwrapper.py` | 10 | 57 |

## 4. 分布

- **族**：library × 20（三产出版仓库均为 Python 库仓，切片落在单包内 → 全 library；web/api/cli 族需对应形态的上游仓，属后续扩充）
- **难度**：easy × 8、hard × 6、medium × 6（切片文件数 / hidden 数 / 跨度启发式）
- **hidden 测试数**：min 0 / max 37 / 合计 291；**p2p 测试数**：min 21 / max 347 / 合计 3696
- **特性跨度（提交数）**：3–12（全部 ≥2，满足 D1 跨 commit 特性粒度）

## 5. 验证结果

- 三端验证 **20/20 valid**（2026-12-31）；判定记录存证在 `.fenix/verify-evidence/add-l2-featurebench-derivation/l2a_final/`（评测侧主树，逐任务 4 端摘要可回查；run 内运行区副本为 `evaluation/runs/l2a_final/`，gitignored）。manifest `data/l2a/l2a_manifest.json` `valid_count=20`，由 `l2_validate.py --update-manifest` 重建（仅 valid 入册）。
- 复跑：`python3 evaluation/l2_validate.py --src-subdir src --results evaluation/runs/l2a_final --update-manifest`（src-layout 仓需 `--src-subdir src` 使历史工作树优先于已安装包；对平铺仓该 PYTHONPATH 条目指向不存在路径，无害）。

## 6. 已知局限与人工抽检口径

1. **文件级 F2P 任务**：l2a-05、l2a-06、l2a-07、l2a-08 共 4 个任务的 hidden 集为整文件（`task.md` 内测试名解析为空如实标注）。文件级三端语义成立且已逐任务真实验证；抽检时以「文件级 F2P」口径理解其目标行为描述。
2. **族单一**：全部 library；扩充 web/api/cli/migration 族需引入对应形态上游仓（见 SPEC design D3）。
3. **同仓同文件多锚点**：humanize 8 任务共享 `tests/test_number.py` 等文件的不同 (base, reference) 锚点，跨任务非独立（评测聚合时应按仓库分层，不视作 20 个独立样本）。

### 人工抽检口径

抽检目标只有一项：**描述自洽**——`task.md` 的目标行为描述与 hidden 测试所断言的行为一致、运行说明可照做、锚点提交在仓库真实存在。每任务抽检约 2 分钟：对照 `task.md`「目标行为」节与 `hidden_tests.py` 中的断言；不需要实跑派生/验证链（已由三端验证自动化兜底）。
