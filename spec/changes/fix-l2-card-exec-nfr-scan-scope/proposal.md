## Why

first_eval L2 首格 `api-01.fenix`：hidden 测试 3/3 过、SPEC done，但 `nfr_tests.py` rc=1 → verdict=fail。根因：fenix 臂在产物工作区注入 `.fenix/`（含指向钉扎外科医生副本的 `core/`、`fenixd.py`、`__init__.py` 软链），而 `l2_card_exec` 在 `judge_workspace` **之前**已 `remove_surgeon_worktree` 清掉副本 → 软链悬空；30 张卡的 `nfr_tests.py` 用 `WS.rglob("*.py")` 扫整个工作区且 `EXCLUDE_DIRS={"seed","__pycache__"}`，`pathlib.rglob` 跟随目录软链 → `FileNotFoundError`。bare 臂无 `.fenix/` 注入故 pass——**系统性压低 fenix 臂 L2 通过率**，是评测器缺陷而非 harness 差异。

设计稿：`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`（本 SPEC 对应其 §13.2 清单）。

## What Changes

- `evaluation/l2_card_exec.py::judge_workspace`：调用 `nfr_tests.py` 前，把产物工作区内的 `.fenix/`、`.claude/`、`node_modules/`、`.git/` 等**运行时/工具目录**移入 `EXCLUDE`（通过环境变量 `L2B_NFR_EXCLUDE_DIRS` 传给 nfr_tests，或在调用前把悬空软链清掉）。
- `l2b_validate.py` 同口径（参考实现验证路径一致）。
- 测试：fixture 工作区含 `.fenix/__init__.py` 悬空软链 + 一个合规 impl 文件 → nfr 扫描不报错且只计 impl 文件。

## Capabilities

### New Capabilities
- `l2-nfr-scan-scope`: L2 卡 NFR 扫描排除运行时目录

### Modified Capabilities

（无既有能力的 spec 级需求变更。）

## Impact

- evaluation/l2_card_exec.py
- evaluation/l2b_validate.py
- tests/test_l2_card_exec.py

## Docs Impact

```yaml
no_impact: 评测器判定修复，用户文档无变化
```
