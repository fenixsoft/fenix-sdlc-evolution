## Why

first_eval 切 2 路并行后，`add-cost-observability.bare_agent` 两次 `infra_agent_exit`（0.8s），claude CLI 日志：`--dangerously-skip-permissions cannot be used with root/sudo privileges`。`run_bare` 以 `bypassPermissions` 跑裸 agent，但子进程环境继承自父 shell（`os.environ` 去掉 PYTHONPATH），未显式设 `IS_SANDBOX=1`——此前冒烟能过是因为从 implementer worktree（环境已含 IS_SANDBOX）启动。评测从 DSH shell 启动即系统性失败。当前以 `IS_SANDBOX=1 python3 run_evaluation.py` 环境修复绕过，但评测器应自洽。

设计稿：`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`（本 SPEC 对应其 §13.2 清单）。

## What Changes

- `evaluation/run_bare.py`：构造裸 agent 子进程 env 时显式 `env['IS_SANDBOX']='1'`（与 CLAUDE_CONFIG_DIR 隔离同处），不依赖父环境。
- 测试：monkeypatch 父环境无 IS_SANDBOX，断言子进程 env 含 IS_SANDBOX=1。

## Capabilities

### New Capabilities
- `bare-arm-sandbox-env`: 裸臂子进程显式沙箱环境变量

### Modified Capabilities

（无既有能力的 spec 级需求变更。）

## Impact

- evaluation/run_bare.py
- tests/test_run_bare.py

## Docs Impact

```yaml
no_impact: 评测器环境鲁棒性修复，用户文档无变化
```
