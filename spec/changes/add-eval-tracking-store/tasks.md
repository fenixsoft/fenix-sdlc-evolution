# Tasks: add-eval-tracking-store — MLflow 实验运行库接入

## Deliverables

```yaml
- path: evaluation/tracking.py
  kind: new
- path: evaluation/run_batch.py
  kind: modify
- path: .gitignore
  kind: modify
- path: tests/test_tracking.py
  kind: new
- path: evaluation/README.md
  kind: modify
```

## 1. 适配器

- [ ] 1.1 新建 `evaluation/tracking.py`：`log_run(record, tracking_uri=None)`，params/metrics 映射，null 跳过并返回 skipped
- [ ] 1.2 按 run_id 幂等（已存在则跳过）

## 2. 接入

- [ ] 2.1 `run_batch.py` 写记录后调用 `tracking.log_run`，异常 WARNING
- [ ] 2.2 `.gitignore` 增 `evaluation/tracking.db*`

## 3. 测试与文档

- [ ] 3.1 `tests/test_tracking.py`（tmp file store）：可查询 / 幂等 / fail-open
- [ ] 3.2 README 模块表增 tracking.py
