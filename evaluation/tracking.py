#!/usr/bin/env python3
"""tracking.py — MLflow 实验运行库适配器（SPEC add-eval-tracking-store）。

把 ``run_replay.py`` 产出的运行记录写入 MLflow tracking 存储（默认 sqlite，
``sqlite:///<仓库根>/evaluation/tracking.db``），供 autoresearch 式循环做跨批次
比较——run=格 · params=行为元组 · metrics=全指标（设计稿 §12.2，零前端工程）。

契约（capability spec eval-tracking-store + design D1/D2/D3）：
- params 取 record 顶层标量字段：spec / arm / harness_sha / config_sha256 /
  patch_sha256 / model_routing / surgeon_commit。dict/list 形态的值（如
  model_routing）以 canonical JSON 串写入——MLflow params 本为字符串类型，
  内容无损；标量展平语义只属于 metrics；
- metrics 取全部数值字段，嵌套对象展平为点路径键（``tokens.in`` /
  ``tokens.out``）；bool 是 int 子类但非数值语义，不入 metrics；
- 值为 None 的键（params 与 metrics 同口径）跳过并计入 skipped
  （``run_replay.py`` 异常路径记录存在字段全 None 形态，写入仍成功）；
  MLflow 亦拒收 NaN/inf metrics，同口径计入 skipped；
- 幂等（任务 1.2）：record 顶层 ``run_id``（``run_replay.py`` 生成的记录
  文件名去扩展名）以 MLflow tag ``eval_run_id`` 承载——MLflow 服务端 run_id
  是自动生成 UUID、不可指定——写入前 search_runs 判存，同一 run_id 重复
  log 不产生第二条 run；
- fail-open（D2）：任何异常只记 WARNING，log_run 返回 False，不阻断批次；
  mlflow 包缺失时同样 WARNING + False（延迟导入）；
- 并发（D3）：写入段进程内 threading.Lock 串行化（``run_batch.py`` 以
  ThreadPoolExecutor 多线程派发）；sqlite 后端对 ``database is locked``
  以有限次退避重试兜底——MLflow SQLAlchemy 引擎不透出 busy_timeout 参数，
  退避重试即其等价物，防 fail-open 静默丢记录。

返回值：
- dict（首次写入成功）：{"logged": True, "run_id", "mlflow_run_id",
  "experiment_id", "params": n, "metrics": n, "skipped": [...]}
- dict（run_id 已存在，幂等跳过）：{"logged": False, "duplicate": True,
  "run_id", "mlflow_run_id"}
- False（任何失败，fail-open；spec「存储不可写」场景返回 False）
"""
from __future__ import annotations

import json
import logging
import math
import threading
import time
from pathlib import Path

EVAL_ROOT = Path(__file__).resolve().parent
REPO_ROOT = EVAL_ROOT.parent

# D1：默认 URI 以仓库根为锚解析为绝对路径，不随进程 CWD 漂移。
DEFAULT_TRACKING_URI = f"sqlite:///{EVAL_ROOT / 'tracking.db'}"
DEFAULT_EXPERIMENT = "eval-runs"
# 幂等载体 tag（design Risks：服务端 run_id 自动生成不可指定）
RUN_ID_TAG = "eval_run_id"

# params = 行为元组（capability spec「运行写入」的字段清单）
PARAM_KEYS = ("spec", "arm", "harness_sha", "config_sha256", "patch_sha256",
              "model_routing", "surgeon_commit")

_LOG = logging.getLogger("eval.tracking")
_WRITE_LOCK = threading.Lock()  # D3：写入段进程内互斥
_SQLITE_LOCK_RETRIES = 4  # database is locked 退避重试次数（busy_timeout 等价物）


def _flatten(record: dict, prefix: str = "") -> tuple[dict, list]:
    """深度展平数值字段为点路径 metrics 键；None（与 NaN/inf）键计入 skipped。

    bool 不入 metrics（int 子类但非数值语义）；str/list 等非数值叶子忽略。
    """
    metrics: dict = {}
    skipped: list = []
    items = record.items() if isinstance(record, dict) else []
    for key, value in items:
        path = f"{prefix}.{key}" if prefix else str(key)
        if value is None:
            skipped.append(path)
        elif isinstance(value, bool):
            continue
        elif isinstance(value, (int, float)):
            if isinstance(value, float) and not math.isfinite(value):
                skipped.append(path)  # MLflow 拒收 NaN/inf，与 None 同口径
            else:
                metrics[path] = float(value)
        elif isinstance(value, dict):
            sub_metrics, sub_skipped = _flatten(value, path)
            metrics.update(sub_metrics)
            skipped.extend(sub_skipped)
    return metrics, skipped


def _param_value(value) -> str:
    """params 序列化：str 原样；标量 str()；dict/list 以 canonical JSON 保内容。"""
    if isinstance(value, str):
        return value
    if isinstance(value, bool):
        return json.dumps(value)
    if isinstance(value, (int, float)):
        return str(value)
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def _artifact_location(tracking_uri: str) -> str | None:
    """experiment 工件根：本地存储显式落位，防 mlruns/ 随 CWD 漂移散落。

    sqlite（默认）落 evaluation/runs/tracking-artifacts/（runs/ 已整体
    gitignored，运行时产物纪律一致）；本地路径/file: URI 落存储根旁；
    http(s) 服务端由服务端管默认值（返回 None 不指定）。
    """
    if tracking_uri.startswith("sqlite:"):
        return (EVAL_ROOT / "runs" / "tracking-artifacts").as_uri()
    if tracking_uri.startswith(("http://", "https://")):
        return None
    path = tracking_uri[len("file://"):] if tracking_uri.startswith("file://") else tracking_uri
    return str(Path(path) / "tracking-artifacts")


def _is_locked_error(exc: Exception) -> bool:
    """sqlite 并发写锁冲突判定（SQLAlchemy 会包一层 OperationalError）。"""
    text = str(exc).lower()
    return "database is locked" in text or "database table is locked" in text


def log_run(record, tracking_uri=None, experiment=None):
    """把一条运行记录写入 MLflow（幂等、fail-open）。返回值见模块 docstring。"""
    if not isinstance(record, dict) or not record.get("run_id"):
        _LOG.warning("tracking: 记录缺 run_id（或非对象），跳过写入")
        return False
    run_id = str(record["run_id"])
    uri = tracking_uri or DEFAULT_TRACKING_URI
    exp_name = experiment or DEFAULT_EXPERIMENT
    metrics, skipped = _flatten(record)
    params = {}
    for key in PARAM_KEYS:
        value = record.get(key)
        if value is None:
            continue  # 已由 _flatten 计入 skipped（params 与 metrics 同口径）
        params[key] = _param_value(value)
    seen: set = set()
    skipped = [k for k in skipped if not (k in seen or seen.add(k))]
    try:
        # 延迟导入：mlflow 缺失/损坏时走 fail-open（WARNING + False），模块
        # 本体 import 保持零第三方依赖（conftest 环境继承策略不受影响）。
        from mlflow.entities import ViewType
        from mlflow.tracking import MlflowClient
    except Exception as e:  # noqa: BLE001 — fail-open：依赖缺失不阻断批次
        _LOG.warning("tracking: mlflow 不可用（%s），跳过写入（不阻断批次）", e)
        return False

    filter_string = f"tags.`{RUN_ID_TAG}` = '{run_id.replace(chr(39), chr(39) * 2)}'"

    def _write() -> dict:
        client = MlflowClient(tracking_uri=uri)
        exp = client.get_experiment_by_name(exp_name)
        if exp is None:
            try:
                exp_id = client.create_experiment(
                    exp_name, artifact_location=_artifact_location(uri))
            except Exception as e:  # noqa: BLE001 — 并发同名 experiment 竞态
                if "already exists" not in str(e).lower():
                    raise
                exp = client.get_experiment_by_name(exp_name)
                if exp is None:
                    raise
            else:
                exp = client.get_experiment(exp_id)
        existing = client.search_runs([exp.experiment_id], filter_string=filter_string,
                                      run_view_type=ViewType.ALL, max_results=1)
        if existing:
            return {"logged": False, "duplicate": True, "run_id": run_id,
                    "mlflow_run_id": existing[0].info.run_id}
        run = client.create_run(exp.experiment_id, tags={
            RUN_ID_TAG: run_id, "mlflow.runName": run_id})
        mlflow_run_id = run.info.run_id
        for k, v in params.items():
            client.log_param(mlflow_run_id, k, v)
        for k, v in metrics.items():
            client.log_metric(mlflow_run_id, k, v)
        client.set_terminated(mlflow_run_id, "FINISHED")
        return {"logged": True, "run_id": run_id, "mlflow_run_id": mlflow_run_id,
                "experiment_id": exp.experiment_id, "params": len(params),
                "metrics": len(metrics), "skipped": skipped}

    with _WRITE_LOCK:  # D3：写入段进程内串行化（多线程派发共享一个 sqlite）
        for attempt in range(_SQLITE_LOCK_RETRIES):
            try:
                return _write()
            except Exception as e:  # noqa: BLE001 — fail-open（D2）
                if _is_locked_error(e) and attempt < _SQLITE_LOCK_RETRIES - 1:
                    time.sleep(0.5 * (attempt + 1))  # 退避重试（busy_timeout 等价物）
                    continue
                _LOG.warning("tracking: log_run 失败（run_id=%s，%s）；不阻断批次",
                             run_id, e)
                return False
    return False  # 不可达（循环必 return）；类型收敛用
