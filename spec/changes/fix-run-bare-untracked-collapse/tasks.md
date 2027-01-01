# Tasks: fix-run-bare-untracked-collapse — 裸臂沙箱残留误判修复

## Deliverables

```yaml
- path: evaluation/run_bare.py
  kind: modify
- path: tests/test_run_bare.py
  kind: modify
```

## 1. 修复与测试

- [x] 1.1 `evaluation/run_bare.py::_baseline_residue`：status 命令加 `--untracked-files=all`；对仍以 `/` 结尾的目录条目按白名单前缀放行
- [ ] 1.2 `tests/test_run_bare.py` 增两用例：整目录未跟踪白名单路径不判残留；`spec/stray.txt` 判残留
