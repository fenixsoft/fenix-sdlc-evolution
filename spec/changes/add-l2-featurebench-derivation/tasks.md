# Tasks: add-l2-featurebench-derivation — L2 特性任务自动派生

## Deliverables

```yaml
- path: evaluation/l2_derive.py
  kind: new
- path: evaluation/l2_validate.py
  kind: new
- path: data/l2a/l2a_manifest.json
  kind: new
- path: evaluation/reports/l2a_derivation/l2a_derivation_report.md
  kind: new
- path: tests/test_l2_derive.py
  kind: new
- path: tests/fixtures/l2_mini_repo/README.md
  kind: new
- path: tests/fixtures/l2_mini_repo/test_sample.py
  kind: new
- path: docs/help/guides/ablation-protocol.md
  kind: modify
- path: data/l2a/tasks/l2a-01/task.md
  kind: new
- path: data/l2a/tasks/l2a-02/task.md
  kind: new
- path: data/l2a/tasks/l2a-03/task.md
  kind: new
- path: data/l2a/tasks/l2a-04/task.md
  kind: new
- path: data/l2a/tasks/l2a-05/task.md
  kind: new
- path: data/l2a/tasks/l2a-06/task.md
  kind: new
- path: data/l2a/tasks/l2a-07/task.md
  kind: new
- path: data/l2a/tasks/l2a-08/task.md
  kind: new
- path: data/l2a/tasks/l2a-09/task.md
  kind: new
- path: data/l2a/tasks/l2a-10/task.md
  kind: new
- path: data/l2a/tasks/l2a-11/task.md
  kind: new
- path: data/l2a/tasks/l2a-12/task.md
  kind: new
- path: data/l2a/tasks/l2a-13/task.md
  kind: new
- path: data/l2a/tasks/l2a-14/task.md
  kind: new
- path: data/l2a/tasks/l2a-15/task.md
  kind: new
- path: data/l2a/tasks/l2a-16/task.md
  kind: new
- path: data/l2a/tasks/l2a-17/task.md
  kind: new
- path: data/l2a/tasks/l2a-18/task.md
  kind: new
- path: data/l2a/tasks/l2a-19/task.md
  kind: new
- path: data/l2a/tasks/l2a-20/task.md
  kind: new
- path: data/l2a/tasks/l2a-01/hidden_tests.py
  kind: new
- path: data/l2a/tasks/l2a-02/hidden_tests.py
  kind: new
- path: data/l2a/tasks/l2a-03/hidden_tests.py
  kind: new
- path: data/l2a/tasks/l2a-04/hidden_tests.py
  kind: new
- path: data/l2a/tasks/l2a-05/hidden_tests.py
  kind: new
- path: data/l2a/tasks/l2a-06/hidden_tests.py
  kind: new
- path: data/l2a/tasks/l2a-07/hidden_tests.py
  kind: new
- path: data/l2a/tasks/l2a-08/hidden_tests.py
  kind: new
- path: data/l2a/tasks/l2a-09/hidden_tests.py
  kind: new
- path: data/l2a/tasks/l2a-10/hidden_tests.py
  kind: new
- path: data/l2a/tasks/l2a-11/hidden_tests.py
  kind: new
- path: data/l2a/tasks/l2a-12/hidden_tests.py
  kind: new
- path: data/l2a/tasks/l2a-13/hidden_tests.py
  kind: new
- path: data/l2a/tasks/l2a-14/hidden_tests.py
  kind: new
- path: data/l2a/tasks/l2a-15/hidden_tests.py
  kind: new
- path: data/l2a/tasks/l2a-16/hidden_tests.py
  kind: new
- path: data/l2a/tasks/l2a-17/hidden_tests.py
  kind: new
- path: data/l2a/tasks/l2a-18/hidden_tests.py
  kind: new
- path: data/l2a/tasks/l2a-19/hidden_tests.py
  kind: new
- path: data/l2a/tasks/l2a-20/hidden_tests.py
  kind: new
- path: data/l2a/tasks/l2a-01/p2p_tests.py
  kind: new
- path: data/l2a/tasks/l2a-02/p2p_tests.py
  kind: new
- path: data/l2a/tasks/l2a-03/p2p_tests.py
  kind: new
- path: data/l2a/tasks/l2a-04/p2p_tests.py
  kind: new
- path: data/l2a/tasks/l2a-05/p2p_tests.py
  kind: new
- path: data/l2a/tasks/l2a-06/p2p_tests.py
  kind: new
- path: data/l2a/tasks/l2a-07/p2p_tests.py
  kind: new
- path: data/l2a/tasks/l2a-08/p2p_tests.py
  kind: new
- path: data/l2a/tasks/l2a-09/p2p_tests.py
  kind: new
- path: data/l2a/tasks/l2a-10/p2p_tests.py
  kind: new
- path: data/l2a/tasks/l2a-11/p2p_tests.py
  kind: new
- path: data/l2a/tasks/l2a-12/p2p_tests.py
  kind: new
- path: data/l2a/tasks/l2a-13/p2p_tests.py
  kind: new
- path: data/l2a/tasks/l2a-14/p2p_tests.py
  kind: new
- path: data/l2a/tasks/l2a-15/p2p_tests.py
  kind: new
- path: data/l2a/tasks/l2a-16/p2p_tests.py
  kind: new
- path: data/l2a/tasks/l2a-17/p2p_tests.py
  kind: new
- path: data/l2a/tasks/l2a-18/p2p_tests.py
  kind: new
- path: data/l2a/tasks/l2a-19/p2p_tests.py
  kind: new
- path: data/l2a/tasks/l2a-20/p2p_tests.py
  kind: new
```

## 1. 派生器

- [x] 1.1 新建 `evaluation/l2_derive.py`：克隆钉扎 → 运行测试建立基线 → 单测反向依赖切片 → 跨 commit 特性识别 → 任务包落 `data/l2a/tasks/<id>/`（每包含 task.md、hidden_tests.py 与 p2p_tests.py，附 base/reference 提交）
- [x] 1.2 task.md 为实现无关描述（不引用具体函数名以外的实现细节），附 base/reference 提交与运行说明

## 2. 验证器

- [x] 2.1 新建 `evaluation/l2_validate.py`：三端验证（reference F2P / base fail / P2P），invalid 任务标 invalid 不入 manifest
- [x] 2.2 构造最小可派生仓库 fixture `tests/fixtures/l2_mini_repo/`（含 README 与测试）

## 3. 产出 20 任务

- [x] 3.1 选 ≥3 个带测试开源仓库（经本地代理克隆）派生并验证，直至 20 个有效任务
- [x] 3.2 写 `data/l2a/l2a_manifest.json` 与 `evaluation/reports/l2a_derivation/l2a_derivation_report.md`（分布：族 / 难度 / 测试数）

## 4. 测试与文档

- [x] 4.1 `tests/test_l2_derive.py`：fixture 派生 1 任务且 validate 通过
- [x] 4.2 经 `/fenix-docs` 写作入口修订 `docs/help/guides/ablation-protocol.md`：新增「L2 路 A 派生」小节（派生/三端验证协议、任务包与 data/l2a/ 产物布局、人工抽检口径）
- [x] 4.3 `evaluation/README.md` 模块表登记 `l2_derive.py` / `l2_validate.py`，目录约定节登记 `data/l2a/` 布局
