# Tasks: fix-run-bare-sandbox-env — 裸臂子进程显式沙箱环境变量

## Deliverables

```yaml
- path: evaluation/run_bare.py
  kind: modify
- path: tests/test_run_bare.py
  kind: modify
```

## 1. 修复与测试

- [ ] 1.1 `evaluation/run_bare.py` 构造子进程 env 处（CLAUDE_CONFIG_DIR 隔离同函数）显式设置 `IS_SANDBOX=1`
- [ ] 1.2 `tests/test_run_bare.py` 增用例：父 env 无 IS_SANDBOX 时子 env 含 IS_SANDBOX=1
