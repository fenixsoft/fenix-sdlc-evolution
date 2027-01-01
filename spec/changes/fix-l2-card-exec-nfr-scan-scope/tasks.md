# Tasks: fix-l2-card-exec-nfr-scan-scope — L2 卡 NFR 扫描排除运行时目录

## Deliverables

```yaml
- path: evaluation/l2_card_exec.py
  kind: modify
- path: evaluation/l2b_validate.py
  kind: modify
- path: tests/test_l2_card_exec.py
  kind: modify
```

## 1. 修复与测试

- [x] 1.1 `evaluation/l2_card_exec.py::judge_workspace`：调用 nfr_tests 前设置 `L2B_NFR_EXCLUDE_DIRS=.fenix,.claude,node_modules,.git` 并清理工作区内指向不存在路径的软链
- [x] 1.2 `evaluation/l2b_validate.py` 同口径
- [x] 1.3 `tests/test_l2_card_exec.py` 增用例：悬空软链工作区 nfr 扫描 rc=0
