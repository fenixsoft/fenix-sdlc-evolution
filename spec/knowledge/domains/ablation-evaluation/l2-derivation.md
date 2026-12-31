# L2 特性任务自动派生
<!-- knowledge: capability=l2-derivation rev=1
     sources=spec/changes/add-l2-featurebench-derivation -->

评测集任务源 A 路：FeatureBench 式管线，从带测试的开源仓库沿单测反向
依赖切片自动派生跨 commit 特性任务包，三端验证自洽后入册，人工只抽检
描述自洽，把 L2 绿地任务的出题成本降为自动化。

## 规则

- 派生输入为钉扎克隆的上游仓库（`--ref` 钉分支/提交，克隆经本地代理）；
  任务粒度为跨 ≥2 commit 的特性，由单测反向依赖切片得到影响范围。
- 每个任务包固定三件落盘：`task.md`（实现无关描述——目标行为由隐藏测试
  定义，不含实现细节）、`hidden_tests.py`（F2P 判定）、`p2p_tests.py`
  （同模块其余测试，防回归）；base_commit / reference_commit 不落盘，
  由 manifest 逐任务登记。
- 隐藏测试与 P2P 测试自上游仓库原样抽取落盘，不改写。
- 三端自洽门槛：reference 提交上隐藏测试全过、base 提交上至少一条失败、
  P2P 两端全过；任一不满足该任务标 invalid，不入 manifest。
- 规模门槛：`data/l2a/l2a_manifest.json` 含 20 个有效任务
  （`valid_count = 20`），每任务带 `family` 标签。
- family 六族：web / api / cli / library / migration / cross-module。
- 许可证卫生：任务包只存测试与描述，不存上游源码；源码经克隆临时获取。
- 任务过易/过难由 validate 报告的分布暴露，人工抽检描述自洽。

## 关键行为

- 管线顺序：`l2_derive.py` 派生 → `l2_validate.py --update-manifest`
  三端验证并重建 manifest；manifest 仅含 valid 任务，invalid 与未验证
  任务不入册。
- manifest 每任务登记：task_id / repo / repo_name / family /
  family_source / difficulty / base_commit / reference_commit /
  span_commits / hidden_test_path / p2p_test_path / 测试计数 /
  validated_at；当前批次 20 任务均为 library 族（operator 标注）。
- `task.md` 结构：背景（仓库钉扎与 base 状态）→ 目标行为（隐藏测试
  定义）→ 影响范围（反向切片文件清单）→ 运行说明（判定协议）。
- 派生搜索参数：`--max-commits`（默认 400）、`--max-per-file`（默认 1，
  每测试文件最多派 1 个任务）、`--p2p-budget`（默认 4）、`--limit`
  （默认 10，单次最多派生数）、`--exclude-file` 排除清单、
  `--task-id-start` 编号起点。
- 两工具均带 `--validate` 环境自检模式；fixture
  `tests/fixtures/l2_mini_repo/` 派生出 1 个任务包且 manifest 记录
  family，守卫管线对任意带测试仓库可重复。

## 代码锚点

- 主实现：`evaluation/l2_derive.py`（派生器）、
  `evaluation/l2_validate.py`（三端验证与 manifest 重建）
- 单源符号：`FAMILIES` 六族枚举（`evaluation/l2_derive.py`）
- 消费方：`data/l2a/tasks/l2a-<nn>/` 任务包与
  `data/l2a/l2a_manifest.json`（评测集任务源 A 路）
- 守卫测试：`tests/test_l2_derive.py`（fixture 派生与 validate 通过、
  invalid 任务包标记、CLI 契约缺参与自检）

## 溯源

- 2026-12-31 add-l2-featurebench-derivation（spec/changes/add-l2-featurebench-derivation/）：新建本页——单测反向切片派生跨 commit 特性任务、三端自洽验证门槛、20 任务 manifest 规模、family 六族标签、测试原样抽取与许可证卫生
