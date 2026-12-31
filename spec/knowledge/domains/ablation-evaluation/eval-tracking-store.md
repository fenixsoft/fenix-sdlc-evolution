# 评测运行库接入
<!-- knowledge: capability=eval-tracking-store rev=1
     sources=spec/changes/add-eval-tracking-store -->

把每条运行记录同步写入 MLflow 实验运行库（run=格 / params=行为元组 /
metrics=全指标），为 autoresearch 式循环提供跨批次比较的查询面。

## 规则

- 适配器为 `evaluation/tracking.py` 的 `log_run(record)`：每条运行记录
  写一条 MLflow run。默认存储 `sqlite:///evaluation/tracking.db`（本地
  sqlite，零网络依赖），`--tracking-uri` 可改指任意 MLflow 地址；默认
  URI 以仓库根为锚解析为绝对路径，不随进程 CWD 漂移。
- params 取 record 顶层标量字段：spec / arm / harness_sha /
  config_sha256 / patch_sha256 / model_routing / surgeon_commit；
  metrics 取全部数值字段，嵌套对象展平为点路径键（如 `tokens.in` /
  `tokens.out`）。
- 值为 null 的键（params 与 metrics 同口径）跳过并计入 skipped；MLflow
  拒收的 NaN/inf metrics 与 null 同口径处理。
- 幂等以 record 顶层 `run_id` 字段（`run_replay.py` 生成的记录文件名去
  扩展名）为 MLflow tag 承载：写入前 search_runs 判存，同一 run_id 重复
  log 不产生第二条 run（MLflow 服务端 run_id 为自动生成 UUID、不可指定，
  不作连接键）。
- fail-open：MLflow 不可用（包缺失、模块不可用、写入异常、存储不可写）
  时 `log_run` 返回 False、只记 WARNING，run_batch 继续，不阻断批次。
- `evaluation/run_batch.py` 在每格运行记录落盘后自动调用写入。
- `evaluation/tracking.db` 为运行时产物，不入库（.gitignore 排除
  `evaluation/tracking.db*`）。
- 依赖固定 `mlflow==3.18.2` 一次性安装；evaluation/README.md 记录依赖
  与安装方式。

## 关键行为

- 并发写串行化：run_batch 以 ThreadPoolExecutor 多线程调度（`--parallel`
  默认 4），`log_run` 写入段以 threading.Lock 进程内互斥，并对 sqlite
  锁冲突做有限次退避重试（busy_timeout 等价物），防 database is
  locked 触发 fail-open 丢记录。
- `log_run` 返回写入摘要 dict：experiment_id / params 数 / metrics 数 /
  skipped 列表。
- mlflow 3.x 对本地 FileStore 默认进入 maintenance mode：测试以 tmp
  file store 形态运行需显式 `MLFLOW_ALLOW_FILE_STORE=true`。

## 代码锚点

- 主实现：`evaluation/tracking.py`
- 单源符号：`log_run(record, tracking_uri=None, experiment=None)`
- 消费方：`evaluation/run_batch.py`（每格落盘后 fail-open 调用）
- 守卫测试：`tests/test_tracking.py`

## 溯源

- 2026-12-31 add-eval-tracking-store（spec/changes/add-eval-tracking-store/）：新建本页——log_run 写入契约（params/metrics 口径与 skipped）、run_id tag 幂等、fail-open 与并发写串行化
