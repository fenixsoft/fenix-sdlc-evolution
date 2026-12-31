"""tests/test_tracking.py — tracking.py 契约用例（SPEC add-eval-tracking-store 任务 3.1）。

锁定契约（capability spec eval-tracking-store 三场景 + design D1/D2/D3）：
- 可查询：fixture 记录 log 后按 run_id 查询，params.arm 与 metrics.tokens.in
  相符；嵌套对象展平为点路径键（tokens.in / tokens.out）；
- 幂等：同一 run_id 重复 log 不产生第二条 run（tag eval_run_id 承载 + 判存）；
- fail-open：tracking-uri 指向不可写路径 → log_run 返回 False，只记 WARNING；
- null 跳过：params/metrics 的 None 键跳过并计入 skipped（run_replay.py 异常
  路径字段全 None 记录形态仍可写入）；
- D1：默认 URI 以仓库根为锚绝对路径，不随进程 CWD 漂移；
- 接入面（任务 2.1）：run_batch._log_tracking 对 run_record 为空的格子跳过、
  正常记录可写入、失败不抛异常（fail-open 不阻断批次）。

夹具纪律：tmp file store（mlflow FileStore 落 pytest tmp_path），不触
evaluation/tracking.db 与 evaluation/runs/ 实验残留。mlflow 3.x 对 FileStore
后端默认 maintenance mode，须显式 ``MLFLOW_ALLOW_FILE_STORE=true`` 启用——
在模块顶部、任何 mlflow 存储创建前设置（生产默认 sqlite 后端不受影响）。

被测体形态说明：tracking.py 是库适配器（无 CLI 面），故按模块公共 API
importlib 直载（避免 sys.path 污染测试进程）；run_batch.py 的 tracking 接入
函数同样按模块形态加载验证。
"""

from __future__ import annotations

import importlib.util
import json
import logging
import os
import sys
from pathlib import Path

# mlflow 3.x FileStore maintenance-mode 显式启用（须先于任何 mlflow 存储创建）
os.environ.setdefault("MLFLOW_ALLOW_FILE_STORE", "true")

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EVAL_ROOT = PROJECT_ROOT / "evaluation"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def tracking():
    return _load_module("eval_tracking_under_test", EVAL_ROOT / "tracking.py")


@pytest.fixture(scope="module")
def run_batch():
    return _load_module("eval_run_batch_under_test", EVAL_ROOT / "run_batch.py")


def _query_by_run_id(store: str, run_id: str):
    """按 run_id 查询（MlflowClient 绑定 tmp store URI；查不到返回 None）。"""
    from mlflow.entities import ViewType
    from mlflow.tracking import MlflowClient

    client = MlflowClient(tracking_uri=store)
    exp = client.get_experiment_by_name("eval-runs")
    if exp is None:
        return None
    runs = client.search_runs(
        [exp.experiment_id],
        filter_string=f"tags.`eval_run_id` = '{run_id}'",
        run_view_type=ViewType.ALL,
    )
    return runs[0] if runs else None


def _count_runs(store: str) -> int:
    from mlflow.tracking import MlflowClient

    client = MlflowClient(tracking_uri=store)
    exp = client.get_experiment_by_name("eval-runs")
    if exp is None:
        return 0
    return len(client.search_runs([exp.experiment_id]))


def _make_record(run_id="spec-a.baseline.20261231T000000Z", **over) -> dict:
    """运行记录夹具（形态对齐 run_replay._build_record 产出 schema）。"""
    record = {
        "run_id": run_id,
        "arm": "baseline",
        "spec": "spec-a",
        "group": "S",
        "patient_commit": "p" * 40,
        "surgeon_commit": "abc1234",
        "mechanism": None,
        "patch_sha256": None,
        "config_sha256": "c" * 64,
        "model_routing": {"planner": "glm", "judge": "glm"},
        "replay_start_status": "ready",
        "daemon_final_status": "completed",
        "daemon_rc": 0,
        "blocked_parked": None,
        "parked_reason": None,
        "harness_sha": "def5678",
        "error": None,
        "rounds": 3,
        "tokens": {"in": 1234, "out": 567},
        "cost_usd": 0.42,
        "wallclock": 611.3,
        "timeout_s": 3600,
        "timed_out": False,
        "rerun": False,
    }
    record.update(over)
    return record


# ── 可查询（capability spec Scenario「可查询」）─────────────────────────────

def test_log_and_query(tracking, tmp_path):
    store = str(tmp_path / "store")
    result = tracking.log_run(_make_record(), tracking_uri=store)
    assert result and result["logged"] is True
    assert result["params"] == 6  # spec/arm/surgeon_commit/config_sha256/model_routing/harness_sha
    assert result["metrics"] == 7  # rounds/daemon_rc/tokens.in/tokens.out/cost_usd/wallclock/timeout_s
    run = _query_by_run_id(store, result["run_id"])
    assert run is not None
    assert run.data.params["arm"] == "baseline"
    assert run.data.params["spec"] == "spec-a"
    assert run.data.params["harness_sha"] == "def5678"
    assert run.data.params["surgeon_commit"] == "abc1234"
    # dict 形态 params 以 canonical JSON 串保内容
    assert json.loads(run.data.params["model_routing"]) == {"planner": "glm", "judge": "glm"}
    # 嵌套展平点路径键
    assert run.data.metrics["tokens.in"] == 1234
    assert run.data.metrics["tokens.out"] == 567
    assert run.data.metrics["cost_usd"] == pytest.approx(0.42)
    assert run.data.tags["eval_run_id"] == result["run_id"]
    # null 键计入 skipped（params 与 metrics 同口径）
    assert "patch_sha256" in result["skipped"]
    assert "mechanism" in result["skipped"]
    assert "error" in result["skipped"]
    # bool 不入 metrics（非数值语义）
    assert "timed_out" not in run.data.metrics
    assert "rerun" not in run.data.metrics


# ── 幂等（capability spec Scenario「重复 log」）────────────────────────────

def test_idempotent(tracking, tmp_path):
    store = str(tmp_path / "store")
    record = _make_record(run_id="spec-b.wo_verify_engine.20261231T010000Z")
    first = tracking.log_run(record, tracking_uri=store)
    assert first and first["logged"] is True
    second = tracking.log_run(record, tracking_uri=store)
    assert second and second["logged"] is False
    assert second["duplicate"] is True
    assert second["mlflow_run_id"] == first["mlflow_run_id"]
    # tracking 中该 run_id 仅一条
    assert _count_runs(store) == 1


# ── fail-open（capability spec Scenario「存储不可写」）──────────────────────

def test_fail_open_unwritable_path(tracking, tmp_path, caplog):
    blocker = tmp_path / "blocker.txt"
    blocker.write_text("x", encoding="utf-8")
    bad_uri = str(blocker / "sub")  # 目录位被既有文件占据 → 创建必败
    with caplog.at_level(logging.WARNING, logger="eval.tracking"):
        result = tracking.log_run(_make_record(), tracking_uri=bad_uri)
    assert result is False  # 返回 False，异常不外抛
    assert any(r.levelno == logging.WARNING for r in caplog.records)


def test_fail_open_missing_run_id(tracking, tmp_path):
    record = _make_record()
    record.pop("run_id")
    assert tracking.log_run(record, tracking_uri=str(tmp_path / "store")) is False


# ── null 跳过（run_replay.py 异常路径字段全 None 形态）──────────────────────

def test_all_null_record_skipped(tracking, tmp_path):
    store = str(tmp_path / "store")
    record = _make_record(run_id="spec-a.baseline.20261231T020000Z")
    record.update({
        "surgeon_commit": None, "config_sha256": None, "model_routing": None,
        "harness_sha": None, "patch_sha256": None,
        "daemon_rc": None, "rounds": None, "timeout_s": None,
        "tokens": {"in": None, "out": None}, "cost_usd": None, "wallclock": None,
    })
    result = tracking.log_run(record, tracking_uri=store)
    assert result and result["logged"] is True
    assert result["metrics"] == 0  # 全部数值字段为 null → metrics 空
    for key in ("surgeon_commit", "config_sha256", "model_routing", "harness_sha",
                "patch_sha256", "daemon_rc", "rounds", "timeout_s",
                "tokens.in", "tokens.out", "cost_usd", "wallclock"):
        assert key in result["skipped"]
    # 写入仍成功且可查询：params 里非 null 的行为元组在场
    run = _query_by_run_id(store, result["run_id"])
    assert run is not None
    assert run.data.params["arm"] == "baseline"
    assert run.data.params["spec"] == "spec-a"
    assert run.data.metrics == {}


# ── D1：默认 URI 仓库根锚定 ────────────────────────────────────────────────

def test_default_uri_repo_anchored(tracking):
    uri = tracking.DEFAULT_TRACKING_URI
    assert uri.startswith("sqlite:///")
    path = uri[len("sqlite:///"):]
    assert path.startswith("/")  # 绝对路径，不随进程 CWD 漂移
    assert Path(path).resolve() == (EVAL_ROOT / "tracking.db").resolve()


# ── 接入面（任务 2.1）：run_batch._log_tracking ────────────────────────────

def test_run_batch_hook_skip_and_write(run_batch, tracking, tmp_path, capsys):
    store = str(tmp_path / "store")
    record_path = tmp_path / "spec-a.baseline.20261231T030000Z.json"
    record_path.write_text(json.dumps(_make_record(
        run_id="spec-a.baseline.20261231T030000Z"), ensure_ascii=False),
        encoding="utf-8")
    # run_record 为空（rebuild 失败行）：直接跳过，不写不报
    run_batch._log_tracking({"run_record": None}, store)
    assert capsys.readouterr().err == ""
    # 正常记录：写入后可查询
    run_batch._log_tracking({"run_record": str(record_path)}, store)
    out = capsys.readouterr().out
    assert "已写入" in out
    run = _query_by_run_id(store, "spec-a.baseline.20261231T030000Z")
    assert run is not None
    assert run.data.params["arm"] == "baseline"


def test_run_batch_hook_fail_open(run_batch, tmp_path, capsys):
    blocker = tmp_path / "blocker.txt"
    blocker.write_text("x", encoding="utf-8")
    record_path = tmp_path / "rec.json"
    record_path.write_text(json.dumps(_make_record(run_id="spec-a.baseline.20261231T040000Z"),
                                      ensure_ascii=False), encoding="utf-8")
    bad_uri = str(blocker / "sub")  # 不可写路径
    run_batch._log_tracking({"run_record": str(record_path)}, bad_uri)
    err = capsys.readouterr().err
    assert "不阻断批次" in err
    assert "Traceback" not in err


def test_run_batch_hook_record_unreadable(run_batch, tmp_path, capsys):
    broken = tmp_path / "broken.json"
    broken.write_text("{not json", encoding="utf-8")
    run_batch._log_tracking({"run_record": str(broken)}, str(tmp_path / "store"))
    err = capsys.readouterr().err
    assert "运行记录不可读" in err
