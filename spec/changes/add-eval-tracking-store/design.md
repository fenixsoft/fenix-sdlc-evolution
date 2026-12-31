## Context

本 SPEC 是评测集程序（`docs/research/2026-12-31-auto-research-loop-eval-set-design.md`）的一个交付单元；模式 fast-track。依赖：无硬依赖——设计稿 §13.2 清单对 06 列波次依赖 05（`add-eval-observability-report`），属软依赖；本 SPEC 读取的记录字段（run_id / spec / arm / harness_sha / config_sha256 / patch_sha256 / model_routing / surgeon_commit）已存在于现行 `run_replay.py` 记录 schema（异常路径存在字段全 None 形态），无需等待其他 SPEC。执行时机：立即。

## Goals

- 幂等、fail-open、零网络依赖（存储为本地 sqlite，不依赖网络服务；mlflow 包需一次性安装，见 D1）

## Decisions

- D1 默认 sqlite 存储（`sqlite:///evaluation/tracking.db`，mlflow SQLAlchemy backend），`--tracking-uri` 可改。默认 URI 必须以仓库根为锚解析为绝对路径，不允许随进程 CWD 漂移。
- D2 任何异常只记 WARNING，不影响批次
- D3 并发写串行化：`run_batch.py` 以 ThreadPoolExecutor 多线程调度（`--parallel` 默认 4），`log_run` 写入段须进程内互斥（threading.Lock）串行化，并对 sqlite 连接设 busy_timeout（或等价重试），防 `database is locked` 触发 fail-open 后丢记录

## Risks

- metrics/params 含 null → MLflow 不接受 None，跳过并记录 skipped 列表（params 与 metrics 同口径；`run_replay.py` 异常路径记录存在字段全 None 形态）
- 并发写 sqlite 锁冲突 → 见 D3
- run_id 幂等载体：MLflow 服务端 run_id 为自动生成 UUID、不可指定；幂等以 record 顶层 `run_id` 字段（`run_replay.py` 生成，即记录文件名去扩展名）为 MLflow tag 承载，写入前 search_runs 判存
