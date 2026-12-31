# ADR-013：评测运行库选 MLflow 本地存储，幂等以 run_id tag 承载

date: 2026-12-31
status: accepted

## Context

autoresearch 式循环需要一个跨批次比较的运行库；MLflow tracking 的 run=格 / params=行为元组 / metrics=全指标模型天然契合，零前端工程。两个约束：MLflow 服务端 run_id 为自动生成 UUID、不可指定；`run_batch.py` 以 ThreadPoolExecutor 多线程调度（`--parallel` 默认 4），共享同一个 sqlite 后端，锁冲突会触发 fail-open 丢记录。

## Decision

- 运行库机制选 MLflow，默认后端为本地 sqlite（`sqlite:///evaluation/tracking.db`），零网络依赖；`--tracking-uri` 可改指任意 MLflow 地址。默认 URI 必须以仓库根为锚解析为绝对路径，不允许随进程 CWD 漂移。
- 幂等不依赖 MLflow 服务端 run_id：以 record 顶层 `run_id` 字段（`run_replay.py` 生成的记录文件名去扩展名）作为 MLflow tag 承载，写入前 search_runs 判存。
- 写入一律 fail-open（任何异常只记 WARNING，不阻断批次）；写入段以 threading.Lock 进程内互斥，sqlite 锁冲突以有限次退避重试兜底。

## Consequences

- 后续一切跨批次比较与查询统一走该运行库与 run_id tag 口径，不得另起查询面，也不得以 MLflow 服务端 run_id 作连接键。
- tracking.db 是运行时产物不入库；mlflow 成为评测链路的第二个第三方依赖（固定 3.18.2），mlflow 3.x FileStore maintenance mode 行为需在测试侧显式开启（`MLFLOW_ALLOW_FILE_STORE=true`）。
