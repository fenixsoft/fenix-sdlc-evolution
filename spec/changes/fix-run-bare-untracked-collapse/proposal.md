## Why

第一次评估（first_eval）L1 层：`v2-run-stream-modal.bare_agent` 0.4s 即 rc=1「沙箱非新鲜（untracked=['spec/']）」。根因：`run_bare._baseline_residue` 用 `git status --porcelain` 盘点，git 对整目录未跟踪的 `spec/` 只输出折叠的目录项 `spec/`，不匹配白名单前缀 `spec/changes/<spec>/`，被误判为上一轮残留；R 组患者（Sep 期提交无 tracked spec/）必中。该缺陷会系统性废掉全部 20 个 bare_agent 格（第一次评估的对照臂）。

设计稿：`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`（本 SPEC 对应其 §13.2 清单）。

## What Changes

- `evaluation/run_bare.py::_baseline_residue`：`git status --porcelain --untracked-files=all`（逐文件列出，匹配白名单前缀）；对仍为目录形态的条目按前缀递归放行其下全部文件（兼容折叠输出）。
- 回归测试：fixture 沙箱中 `spec/` 整目录未跟踪、内含 `spec/changes/<spec>/tasks.md` → 不判残留；`spec/stray.txt` → 判残留。

## Capabilities

### New Capabilities
- `bare-arm-residue-fix`: 裸臂沙箱残留误判修复

### Modified Capabilities

（无既有能力的 spec 级需求变更。）

## Impact

- evaluation/run_bare.py
- tests/test_run_bare.py

## Docs Impact

```yaml
no_impact: 评测器内部判定修复，用户文档无变化
```
