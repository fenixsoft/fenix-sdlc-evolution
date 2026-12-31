"""tests/test_l2_card_exec.py — L2 卡执行器契约用例（SPEC add-l2-card-executor 4.1）。

锁定契约：
- 运行记录 schema（specs/l2-card-executor「端到端执行」）：hidden_passed 为
  true/false、status_source=l2b_validate、含 tokens / wallclock / rounds / 终态；
- 两臂可比（「两臂可比」）：同一张卡 fenix 与 bare_agent 记录键集合一致，
  arm 分别为 fenix / bare_agent；
- 判定来源为 l2b_validate（design D3）：verdict 只由隐藏测试 + NFR 测试推导，
  不读 fenix / 裸 agent 自述；
- 批量接入（「批量接入」）：run_batch --layer l2b 按 卡×两臂 生成调度表，
  与 --plan 互斥。

形态：模块装载 + 常量/函数覆写（test_run_bare 同款），mock 裸 agent 与 stub
外科医生三件套全部 tmp 自造，不触真实 daemon / 真实 LLM / 网络；run_batch
dry-run 为黑盒 subprocess（不执行格子）。
"""

from __future__ import annotations

import importlib.util
import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SUBPROCESS_TIMEOUT_S = 60

CARD_ID = "l2b_card_mini"

# 夹具卡（tests/fixtures/l2b_card_mini，SPEC 3.1 交付物本身）：deliverable
# 模块名 mini_calc.py，正确实现与错误实现各一份
GOOD_IMPL = "def add(a, b):\n    return a + b\n"
BAD_IMPL = "def add(a, b):\n    return a * b\n"

MOCK_AGENT_TEMPLATE = '''#!/usr/bin/env python3
"""mock 裸 agent：忽略参数，在 cwd 写出预设交付并回 JSON 结果。"""
import json
from pathlib import Path
Path("mini_calc.py").write_text({impl!r}, encoding="utf-8")
print(json.dumps({{"result": "ok", "is_error": False,
                  "usage": {{"input_tokens": 10, "cache_read_input_tokens": 0,
                            "cache_creation_input_tokens": 0, "output_tokens": 5}},
                  "total_cost_usd": 0.01, "num_turns": 1}}))
'''


# ── 模块装载（white-box 常量覆写口径，与 test_run_bare 同款）──────────────


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _make_mock_agent(root_dir: Path, impl: str) -> Path:
    p = root_dir / "mock_agent.py"
    p.write_text(MOCK_AGENT_TEMPLATE.format(impl=impl), encoding="utf-8")
    p.chmod(p.stat().st_mode | stat.S_IEXEC)
    return p


@pytest.fixture
def root(tmp_path, monkeypatch):
    """隔离区：先注册依赖模块实例，再装载 l2_card_exec 并覆写运行时目录。"""
    for name in ("eval_common", "l2b_validate", "run_batch", "run_replay",
                 "run_bare"):
        if name not in sys.modules:
            sys.modules[name] = _load(name, PROJECT_ROOT / "evaluation" / f"{name}.py")
    mod = _load("l2_card_exec_under_test",
                PROJECT_ROOT / "evaluation" / "l2_card_exec.py")
    monkeypatch.setattr(mod, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(mod, "PROJECTS_ROOT", tmp_path / "projects")
    monkeypatch.setattr(mod, "DEFAULT_SURGEON_ROOT", tmp_path / "surgeon")
    (tmp_path / "surgeon").mkdir(exist_ok=True)
    return {"root": tmp_path, "mod": mod}


def _cli_args(root_dir, arm, extra: list) -> list:
    return ["--card", CARD_ID, "--arm", arm,
            "--timeout", "20", "--judge-timeout", "30",
            "--runs-root", str(root_dir / "runs"),
            "--projects-root", str(root_dir / "projects")] + extra


def _sole_record(runs_dir: Path, arm: str) -> dict:
    records = sorted(runs_dir.glob(f"*.{arm}.*.json"))
    assert len(records) == 1, f"期望 {arm} 臂恰一条运行记录，实得 {[p.name for p in records]}"
    return json.loads(records[0].read_text(encoding="utf-8"))


# ── bare_agent 臂：记录 schema 与判定来源 ──────────────────────────────


def test_bare_arm_record_schema_and_status_source(root):
    mod = root["mod"]
    mock = _make_mock_agent(root["root"], GOOD_IMPL)
    rc = mod.main(_cli_args(root["root"], "bare_agent",
                            ["--agent-bin", str(mock)]))
    assert rc == 0, "mock agent 写出正确实现时判定应过（rc=0）"
    rec = _sole_record(root["root"] / "runs", "bare_agent")
    # schema（specs 场景「fixture 卡运行」）：hidden_passed true/false +
    # status_source=l2b_validate + tokens/wallclock/rounds/终态
    assert rec["arm"] == "bare_agent"
    assert rec["card"] == CARD_ID
    assert rec["status_source"] == "l2b_validate"
    assert rec["hidden_passed"] is True
    assert rec["nfr_pass"] is True
    assert rec["verdict"] == "pass"
    for key in ("tokens", "wallclock", "rounds", "final_status", "timed_out",
                "hidden_passed_n", "hidden_total", "nfr_detail", "run_id",
                "recorded_at", "timeout_s"):
        assert key in rec, f"记录缺 schema 键: {key}"
    assert rec["rounds"] == 1  # 单轮（一次非交互调用）
    assert rec["tokens"] == {"in": 10, "out": 5}  # usage 输入侧三项求和（10+0+0）
    assert rec["final_status"] is None  # 裸臂无 daemon 终态


def test_bare_arm_fail_verdict_is_l2b_validate_only(root):
    """判定不读 agent 自述（D3）：mock agent 自称成功但实现错误 → verdict=fail。"""
    mod = root["mod"]
    mock = _make_mock_agent(root["root"], BAD_IMPL)
    rc = mod.main(_cli_args(root["root"], "bare_agent",
                            ["--agent-bin", str(mock)]))
    assert rc == 3, "实现错误时判定应为不过（rc=3，有效信号）"
    rec = _sole_record(root["root"] / "runs", "bare_agent")
    assert rec["hidden_passed"] is False
    assert rec["verdict"] == "fail"
    assert rec["status_source"] == "l2b_validate"
    assert any("隐藏测试" in r for r in rec["reasons"])


# ── fenix 臂（stub 外科医生三件套）与两臂键集合一致 ────────────────────


def _stub_fenix_trio(mod, monkeypatch, deliverable: str):
    """stub prepare_surgeon / register_spec_ready / drive_daemon：不装配真实
    fenixd，daemon 桩写出交付并回 done 终态（判定仍走真实 l2b_validate）。"""

    def _stub_prepare(arm_name, arm, sandbox, fenixd_root, base_commit=None):
        return {"surgeon_base_commit": "stubbed0c0mm1t", "mechanism": "none",
                "config_sha256": "stubbed", "patch_sha256": None,
                "surgeon_checkout": None, "model_routing": {"subagent_model": None}}

    def _stub_drive(sandbox, spec, timeout_s, log_path, *args, **kwargs):
        (Path(sandbox) / "mini_calc.py").write_text(deliverable, encoding="utf-8")
        stats = {"final_status": "done", "daemon_rc": 0, "blocked_parked": False,
                 "parked_reason": None, "rounds": "2", "tokens_in": "1200",
                 "tokens_out": "80", "cost_usd": None, "error": None}
        return stats, False

    monkeypatch.setattr(mod, "prepare_surgeon", _stub_prepare)
    monkeypatch.setattr(mod, "register_spec_ready", lambda *a, **k: None)
    monkeypatch.setattr(mod, "drive_daemon", _stub_drive)


def test_fenix_arm_and_two_arm_key_parity(root, monkeypatch):
    mod = root["mod"]
    _stub_fenix_trio(mod, monkeypatch, GOOD_IMPL)
    rc = mod.main(_cli_args(root["root"], "fenix", []))
    assert rc == 0, "stub daemon 写出正确实现时判定应过（rc=0）"
    fenix_rec = _sole_record(root["root"] / "runs", "fenix")
    assert fenix_rec["arm"] == "fenix"
    assert fenix_rec["final_status"] == "done"
    assert fenix_rec["rounds"] == 2
    assert fenix_rec["tokens"] == {"in": 1200, "out": 80}
    assert fenix_rec["status_source"] == "l2b_validate"
    assert fenix_rec["verdict"] == "pass"

    # 两臂可比（specs 场景「同 schema」）：同一张卡两臂键集合一致，arm 不同
    mock = _make_mock_agent(root["root"], GOOD_IMPL)
    rc = mod.main(_cli_args(root["root"], "bare_agent",
                            ["--agent-bin", str(mock)]))
    assert rc == 0
    bare_rec = _sole_record(root["root"] / "runs", "bare_agent")
    assert set(fenix_rec.keys()) == set(bare_rec.keys()), "两臂记录键集合不一致"
    assert {fenix_rec["arm"], bare_rec["arm"]} == {"fenix", "bare_agent"}


def test_fenix_arm_timeout_maps_to_infra(root, monkeypatch):
    """daemon 超预算 → verdict=infra_timeout（rc=2），判定读数留作快照证据。"""
    mod = root["mod"]
    _stub_fenix_trio(mod, monkeypatch, GOOD_IMPL)

    def _timeout_drive(sandbox, spec, timeout_s, log_path, *args, **kwargs):
        return {"final_status": "implementing", "daemon_rc": None,
                "blocked_parked": False, "parked_reason": None, "rounds": "1",
                "tokens_in": "10", "tokens_out": "2", "cost_usd": None,
                "error": None}, True

    monkeypatch.setattr(mod, "drive_daemon", _timeout_drive)
    rc = mod.main(_cli_args(root["root"], "fenix", []))
    assert rc == 2
    rec = _sole_record(root["root"] / "runs", "fenix")
    assert rec["verdict"] == "infra_timeout"
    assert rec["timed_out"] is True


# ── 四件套确定性生成（design D2） ──────────────────────────────────────


def test_four_pieces_deterministic_generation(root):
    mod = root["mod"]
    card_dir = PROJECT_ROOT / "tests" / "fixtures" / CARD_ID
    pieces = mod.build_four_pieces(CARD_ID, card_dir)
    change_name = mod.change_name_of(CARD_ID)
    assert change_name == "l2b-card-mini"  # 下划线 → kebab
    spec_text = (card_dir / "spec.md").read_text(encoding="utf-8")
    # spec.md 原文入 specs/<cap>/spec.md（零改写）
    assert pieces[f"specs/{change_name}/spec.md"] == spec_text
    tasks = pieces["tasks.md"]
    assert "- [ ] 1.1 REQ-1" in tasks  # REQ 列表生成编号分组
    assert set(pieces) == {"proposal.md", "design.md",
                           f"specs/{change_name}/spec.md", "tasks.md"}


def test_card_not_found_is_scaffold_error(root):
    mod = root["mod"]
    rc = mod.main(_cli_args(root["root"], "bare_agent",
                            ["--card", "no_such_card_xyz"]))
    assert rc == 1


# ── run_batch --layer l2b（黑盒 dry-run，不执行格子） ──────────────────


def test_run_batch_layer_l2b_dispatch_table():
    proc = subprocess.run(
        [sys.executable, str(PROJECT_ROOT / "evaluation" / "run_batch.py"),
         "--layer", "l2b", "--l2b-cards", f"{CARD_ID},l2b_card_mini_b",
         "--l2b-arms", "fenix,bare_agent", "--l2b-name", "l2b_contract_test",
         "--fenixd-root", str(PROJECT_ROOT / "tests" / "fixtures"),
         "--allow-remote",  # dry-run 不触沙箱；fixtures 目录查询宿主仓 remote 仅为联锁放行
         "--dry-run"],
        cwd=str(PROJECT_ROOT), capture_output=True, text=True,
        timeout=SUBPROCESS_TIMEOUT_S, env=dict(os.environ))
    assert proc.returncode == 0, proc.stderr[-400:]
    for cell in ("l2b.l2b_card_mini.fenix", "l2b.l2b_card_mini.bare_agent",
                 "l2b.l2b_card_mini_b.fenix", "l2b.l2b_card_mini_b.bare_agent"):
        assert cell in proc.stdout, f"调度表缺格: {cell}"


def test_run_batch_layer_and_plan_are_exclusive():
    proc = subprocess.run(
        [sys.executable, str(PROJECT_ROOT / "evaluation" / "run_batch.py"),
         "--plan", "evaluation/batches/p1_baseline.json", "--layer", "l2b",
         "--dry-run"],
        cwd=str(PROJECT_ROOT), capture_output=True, text=True,
        timeout=SUBPROCESS_TIMEOUT_S, env=dict(os.environ))
    assert proc.returncode != 0
    assert "--layer" in proc.stderr
