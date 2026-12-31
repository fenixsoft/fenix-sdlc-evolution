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

- [x] 1.1 新建 `evaluation/tracking.py`：`log_run(record, tracking_uri=None)`，params/metrics 映射（嵌套字段展平为 `tokens.in` 点路径键），null 跳过并返回 skipped，写入段进程内加锁串行化（design D3）
- [x] 1.2 按 run_id 幂等（已存在则跳过；run_id 取 record 顶层 `run_id` 字段，以 MLflow tag 承载 + search_runs 判存）
- [x] 1.3 安装并固定 `mlflow` 依赖（评测链路此前仅 PyYAML、无依赖清单；安装后在 evaluation/README.md 记录依赖与安装命令）

## 2. 接入

- [x] 2.1 `run_batch.py` 写记录后调用 `tracking.log_run`（`run_record` 为空的格子——rebuild 失败行——跳过），异常 WARNING
- [x] 2.2 `.gitignore` 增 `evaluation/tracking.db*`

## 3. 测试与文档

- [x] 3.1 `tests/test_tracking.py`（tmp file store）：可查询 / 幂等 / fail-open
- [x] 3.2 README 模块表增 tracking.py；用法段记录 mlflow 依赖安装与 tracking.db 位置
