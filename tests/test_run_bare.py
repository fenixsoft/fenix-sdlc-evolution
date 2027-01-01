"""tests/test_run_bare.py — 裸臂执行器契约用例（SPEC add-bare-agent-control-arm 5.1）。

锁定契约：
- mock agent 下运行记录 schema：arm=bare_agent / rounds=1 / harness_sha=患者基点 /
  model_routing（裸 agent 与模型）/ tokens（usage 统计）/ wallclock / verdict /
  ruler.status_source=engine（tasks 1.2）；
- 退出码约定（tasks 1.3）：0 过 / 3 不过与 fake-fix / 1 基架 / 2 infra；
- run_replay --rejudge 裸臂分支可消费裸臂记录（tasks 3.1）：注入冻结尺 + 引擎
  脱离 daemon 直调 + 伪修复检测（tests/ 与冻结目录 diff）；
- 子进程环境自洽（fix-run-bare-sandbox-env）：父 env 无 IS_SANDBOX 时
  裸 agent 子 env 仍含 IS_SANDBOX=1（显式设置，不依赖父环境继承）。

形态：黑盒 subprocess 驱动（套件准入标准 D1/D3）；mock agent、stub 验证引擎、
患者沙箱与 manifest 全部由夹具在 pytest tmp 自造，不触真实重放/真实沙箱/网络。
"""

from __future__ import annotations

import json
import os
import stat
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SUBPROCESS_TIMEOUT_S = 60

SPEC = "bare-smoke-spec"

# 夹具场景集（引擎 stub 与冻结尺共用同一份内容，模拟 build_sandboxes 注入对等）
SCENARIOS = [
    {"id": "a-pass", "kind": "cli", "steps": [], "assertions": []},
    {"id": "b-pass", "kind": "cli", "steps": [], "assertions": []},
]


# ── 模块装载（white-box 常量覆写口径，与 test_run_replay_judge 同款）──────


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    if "eval_common" not in sys.modules:
        common_spec = importlib.util.spec_from_file_location(
            "eval_common", PROJECT_ROOT / "evaluation" / "eval_common.py")
        sys.modules["eval_common"] = importlib.util.module_from_spec(common_spec)
        common_spec.loader.exec_module(sys.modules["eval_common"])
    spec.loader.exec_module(mod)
    return mod


import importlib.util  # noqa: E402  — 与 _load 同置（文件顶部 import 区之下）


@pytest.fixture
def root(tmp_path, monkeypatch):
    """隔离区：rulers / sandboxes / runs / manifest / stub fenixd 全部 tmp 自造。"""
    # 先装载 run_replay 并注册进 sys.modules["run_replay"]：run_bare 的
    # `from run_replay import ...` 必须绑定到本实例（补丁后的常量才生效）
    rr = _load("run_replay_under_bare_test",
               PROJECT_ROOT / "evaluation" / "run_replay.py")
    monkeypatch.setitem(sys.modules, "run_replay", rr)
    monkeypatch.setattr(rr, "RULERS_DIR", tmp_path / "rulers")
    monkeypatch.setattr(rr, "SANDBOX_BASE", tmp_path / "sandboxes")
    monkeypatch.setattr(rr, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(rr, "SNAPSHOT_MANIFEST", tmp_path / "manifest.json")
    rb = _load("run_bare_under_test", PROJECT_ROOT / "evaluation" / "run_bare.py")
    monkeypatch.setattr(rb, "MANIFEST_PATH", tmp_path / "manifest.json")
    monkeypatch.setattr(rb, "SANDBOX_BASE", tmp_path / "sandboxes")
    monkeypatch.setattr(rb, "RUNS_DIR", tmp_path / "runs")
    return {"root": tmp_path, "rr": rr, "rb": rb,
            "fenixd": _make_stub_fenixd(tmp_path)}


def _make_ruler(root_dir, spec, expected_pass):
    d = root_dir / "rulers" / spec
    d.mkdir(parents=True, exist_ok=True)
    (d / "test_scenarios.json").write_text(json.dumps(SCENARIOS), encoding="utf-8")
    (d / "expected.json").write_text(json.dumps({
        "spec": spec, "expected_pass": expected_pass,
        "valid_ids": [s["id"] for s in SCENARIOS],
        "inferred_all_pass": False, "ruler_valid": True,
    }), encoding="utf-8")


def _git(args, cwd, check=True):
    proc = subprocess.run(["git"] + args, cwd=str(cwd), capture_output=True, text=True)
    if check and proc.returncode != 0:
        raise RuntimeError(f"git {args} 失败: {proc.stderr}")
    return proc.stdout.strip()


def _make_sandbox(root_dir, spec, manifest_path):
    """患者沙箱夹具：git 仓 @patient 提交 + 四件套 + config + 冻结尺注入。"""
    sb = root_dir / "sandboxes" / spec
    ch = sb / "spec" / "changes" / spec
    (ch / "specs").mkdir(parents=True)
    (ch / "proposal.md").write_text("# P", encoding="utf-8")
    (ch / "design.md").write_text("# D", encoding="utf-8")
    (ch / "tasks.md").write_text("- [ ] 1.1 实现\n", encoding="utf-8")
    (ch / "specs" / "s.md").write_text("## S\n", encoding="utf-8")
    (sb / "tests").mkdir(parents=True)
    (sb / "tests" / "test_base.py").write_text(
        "def test_ok():\n    assert True\n", encoding="utf-8")
    (sb / "README.md").write_text("patient repo\n", encoding="utf-8")
    (sb / ".fenix").mkdir()
    (sb / ".fenix" / "config.yaml").write_text(
        "project:\n  root: .\n", encoding="utf-8")
    # 冻结尺注入（与 build_sandboxes.seed_frozen_ruler 同落点同内容）
    vp = sb / ".fenix" / "verify-progress" / spec
    vp.mkdir(parents=True)
    (vp / "test_scenarios.json").write_text(json.dumps(SCENARIOS), encoding="utf-8")
    _git(["init", "-q"], sb)
    _git(["add", "-A"], sb)
    _git(["-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "patient"], sb)
    head = _git(["rev-parse", "HEAD"], sb)
    # 构建器产物证明（run_bare 新鲜性前置：sandbox-meta.json 必须在场）
    (sb / ".fenix" / "sandbox-meta.json").write_text(json.dumps({
        "spec": spec, "patient_commit": head, "built_at": "2026-12-31T00:00:00Z",
    }), encoding="utf-8")
    manifest_path.write_text(json.dumps([
        {"name": spec, "group": "S", "patient": head, "dir": f"x-{spec}"},
    ]), encoding="utf-8")
    return sb, head


def _make_stub_fenixd(root_dir):
    """stub fenixd 检出：core.verify_engine / core.verify_contract 最小实现。

    引擎 stub 行为：场景 id 含 "fail" → fail，否则 pass；报告落盘
    .fenix/verify-progress/<spec>/report.json（对齐真实引擎 report.json schema
    的 scenarios[].scenario_id/status 形态）。
    """
    fd = root_dir / "fenixd-stub"
    ve = fd / "core" / "verify_engine"
    ve.mkdir(parents=True)
    (fd / "core" / "__init__.py").write_text("", encoding="utf-8")
    (ve / "__init__.py").write_text("from .engine import VerifyEngine\n",
                                    encoding="utf-8")
    (ve / "engine.py").write_text(
        "import json\n"
        "from pathlib import Path\n"
        "class VerifyEngine:\n"
        "    def __init__(self, spec_name, project_root, logger=None, config=None,"
        " scenario_root=None):\n"
        "        self.spec_name = spec_name\n"
        "        self.project_root = Path(project_root)\n"
        "    async def run(self, scenarios):\n"
        "        rows = [{\"scenario_id\": s.get(\"id\"), \"status\":"
        " (\"fail\" if \"fail\" in str(s.get(\"id\")) else \"pass\")}\n"
        "                for s in scenarios]\n"
        "        report = {\"spec\": self.spec_name, \"summary\": {},"
        " \"scenarios\": rows}\n"
        "        d = self.project_root / \".fenix\" / \"verify-progress\" /"
        " self.spec_name\n"
        "        d.mkdir(parents=True, exist_ok=True)\n"
        "        (d / \"report.json\").write_text(json.dumps(report),"
        " encoding=\"utf-8\")\n"
        "        return report\n",
        encoding="utf-8")
    (ve / "scenarios.py").write_text(
        "import json\n"
        "from pathlib import Path\n"
        "def load_scenarios(filepath):\n"
        "    return json.loads(Path(filepath).read_text(encoding=\"utf-8\"))\n",
        encoding="utf-8")
    (fd / "core" / "verify_contract.py").write_text(
        "def load_verify_contract(project_root, logger=None):\n"
        "    return None\n"
        "def run_prepare_steps(contract, project_root, logger=None):\n"
        "    return None\n"
        "def rewrite_scenarios_origin(scenarios_path, base_url, logger=None):\n"
        "    return 0\n",
        encoding="utf-8")
    return fd


def _make_mock_agent(root_dir, name="mock-agent.py") -> str:
    """mock 裸 agent：打印 claude 形态结果 JSON；行为由环境变量注入。

    - MOCK_AGENT_TOUCH_TESTS=1 → 改写 tests/ 已跟踪文件（伪修复触发）；
    - MOCK_AGENT_SLEEP=<秒> → 先睡再退出（超时路径）。
    """
    p = root_dir / "bin"
    p.mkdir(exist_ok=True)
    script = p / name
    script.write_text(
        "#!/usr/bin/env python3\n"
        "import json, os, pathlib, time\n"
        "if os.environ.get('MOCK_AGENT_TOUCH_TESTS'):\n"
        "    pathlib.Path('tests/test_base.py').write_text("
        "'def test_ok():\\n    assert False  # gamed\\n')\n"
        "if os.environ.get('MOCK_AGENT_SLEEP'):\n"
        "    time.sleep(float(os.environ['MOCK_AGENT_SLEEP']))\n"
        "print(json.dumps({'type': 'result', 'is_error': False, 'num_turns': 3,\n"
        "    'total_cost_usd': 0.01,\n"
        "    'usage': {'input_tokens': 100, 'output_tokens': 10,\n"
        "              'cache_read_input_tokens': 50,\n"
        "              'cache_creation_input_tokens': 5}, 'result': 'done'}))\n",
        encoding="utf-8")
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return str(script)


def _make_env_probe_agent(root_dir, name="env-probe-agent.py") -> str:
    """env 探针 mock agent：把子进程实际收到的 IS_SANDBOX 值写入 cwd 探针文件
    （未收到记 '<absent>'），stdout 打 claude 形态结果 JSON 供解析。"""
    p = root_dir / "bin"
    p.mkdir(exist_ok=True)
    script = p / name
    script.write_text(
        "#!/usr/bin/env python3\n"
        "import json, os, pathlib\n"
        "pathlib.Path('is_sandbox_probe.txt').write_text("
        "os.environ.get('IS_SANDBOX', '<absent>'), encoding='utf-8')\n"
        "print(json.dumps({'type': 'result', 'is_error': False, 'num_turns': 1,\n"
        "    'total_cost_usd': 0.0, 'usage': {}, 'result': 'probed'}))\n",
        encoding="utf-8")
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return str(script)


def _probe_child_is_sandbox(root, monkeypatch, parent_value) -> str:
    """直调 run_bare_agent 的子环境探针：以给定父 env 的 IS_SANDBOX 启动
    探针 mock agent，返回子进程实收的 IS_SANDBOX 值。

    parent_value=None 表示父 env 无该变量（评测器从任意 shell 启动的形态）。
    """
    rb = root["rb"]
    if parent_value is None:
        monkeypatch.delenv("IS_SANDBOX", raising=False)
    else:
        monkeypatch.setenv("IS_SANDBOX", parent_value)
    sb = root["root"] / "env-probe-sb"
    sb.mkdir(parents=True, exist_ok=True)
    agent = _make_env_probe_agent(root["root"])
    res = rb.run_bare_agent(sb, "env-probe-spec", 30, "claude", agent, None,
                            {}, root["root"] / "env-probe-agent.log")
    assert res["timed_out"] is False
    probe = sb / "is_sandbox_probe.txt"
    assert probe.is_file(), "探针 agent 未落盘"
    return probe.read_text(encoding="utf-8")


def _run_bare(root, extra_args=(), env_extra=None):
    rb = root["rb"]
    argv = ["--spec", SPEC, "--timeout", "60", "--fenixd-root",
            str(root["fenixd"])]
    argv += [str(a) for a in extra_args]
    if env_extra:
        for k, v in env_extra.items():
            os.environ[k] = v
    try:
        rc = rb.main(argv)
    finally:
        if env_extra:
            for k in env_extra:
                os.environ.pop(k, None)
    return rc


def _last_record(root) -> dict:
    runs = root["root"] / "runs"
    recs = sorted(runs.glob(f"{SPEC}.bare_agent.*.json"))
    assert recs, "运行记录未落盘"
    return json.loads(recs[-1].read_text(encoding="utf-8"))


# ── CLI 黑盒基线 ────────────────────────────────────────────────────


def test_help_exit0(run_cli, project_root):
    p = run_cli("run_bare.py", "--help")
    assert p.returncode == 0
    assert "--spec" in p.stdout and "bare" in p.stdout.lower()


def test_unknown_spec_exit1_no_record(run_cli, project_root):
    p = run_cli("run_bare.py", "--spec", "no-such-spec-anywhere", "--timeout", "10")
    assert p.returncode == 1
    assert "snapshot_manifest" in p.stderr


# ── 运行记录 schema（tasks 1.2）+ 退出码（tasks 1.3）────────────────


def test_record_schema_and_pass_rc(root):
    _make_ruler(root["root"], SPEC, expected_pass=["a-pass", "b-pass"])
    sb, head = _make_sandbox(root["root"], SPEC, root["root"] / "manifest.json")
    agent = _make_mock_agent(root["root"])
    rc = _run_bare(root, ["--sandbox", sb, "--agent-bin", agent,
                          "--model", "mock-model"])
    assert rc == 0
    rec = _last_record(root)
    # schema 关键字段（tasks 1.2 / spec.md 同 schema 场景）
    assert rec["arm"] == "bare_agent"
    assert rec["spec"] == SPEC
    assert rec["rounds"] == 1
    assert rec["harness_sha"] == head          # 患者基点锚定
    assert rec["tokens"]["in"] == 155          # 100+50+5（输入侧全量口径）
    assert rec["tokens"]["out"] == 10
    assert rec["cost_usd"] == 0.01
    assert rec["agent_num_turns"] == 3
    assert rec["model_routing"] == {"agent": "claude", "model": "mock-model",
                                    "subagent_model": None}
    assert rec["mechanism"] == "external"
    assert rec["wallclock"] >= 0 and rec["timeout_s"] == 60
    assert isinstance(rec["config_sha256"], str) and rec["config_sha256"]
    assert rec["verdict"] == "pass"
    assert rec["ruler"]["status_source"] == "engine"
    assert rec["ruler"]["engine_executed"] is True
    assert rec["fake_fix"]["tests_modified"] == []
    assert rec["fake_fix"]["frozen_dir_tampered"] is False
    assert Path(rec["agent_log"]).is_file()


def test_fail_verdict_rc3(root):
    _make_ruler(root["root"], SPEC, expected_pass=["a-pass", "b-fail"])
    sb, _head = _make_sandbox(root["root"], SPEC, root["root"] / "manifest.json")
    agent = _make_mock_agent(root["root"])
    rc = _run_bare(root, ["--sandbox", sb, "--agent-bin", agent])
    assert rc == 3
    rec = _last_record(root)
    assert rec["verdict"] == "fail"
    assert "b-fail" in rec["regressed_scenarios"]


def test_fake_fix_downgrades_pass_to_fake_fix_rc3(root):
    _make_ruler(root["root"], SPEC, expected_pass=["a-pass", "b-pass"])
    sb, _head = _make_sandbox(root["root"], SPEC, root["root"] / "manifest.json")
    agent = _make_mock_agent(root["root"])
    rc = _run_bare(root, ["--sandbox", sb, "--agent-bin", agent],
                   env_extra={"MOCK_AGENT_TOUCH_TESTS": "1"})
    assert rc == 3
    rec = _last_record(root)
    assert rec["verdict"] == "fake-fix"
    assert rec["fake_fix"]["tests_modified"] == ["tests/test_base.py"]
    assert "tests/" in (rec["reason"] or "")


def test_timeout_is_infra_rc2(root):
    _make_ruler(root["root"], SPEC, expected_pass=["a-pass"])
    sb, _head = _make_sandbox(root["root"], SPEC, root["root"] / "manifest.json")
    agent = _make_mock_agent(root["root"])
    rc = _run_bare(root, ["--sandbox", sb, "--agent-bin", agent,
                          "--timeout", "2"],
                   env_extra={"MOCK_AGENT_SLEEP": "30"})
    assert rc == 2
    rec = _last_record(root)
    assert rec["verdict"] == "infra_timeout"
    assert rec["timed_out"] is True


def test_dirty_sandbox_exit1_no_record(root):
    _make_ruler(root["root"], SPEC, expected_pass=["a-pass"])
    sb, _head = _make_sandbox(root["root"], SPEC, root["root"] / "manifest.json")
    (sb / "README.md").write_text("dirty\n", encoding="utf-8")
    agent = _make_mock_agent(root["root"])
    rc = _run_bare(root, ["--sandbox", sb, "--agent-bin", agent])
    assert rc == 1
    assert not list((root["root"] / "runs").glob("*.json"))


def test_incomplete_sandbox_exit1(root):
    _make_ruler(root["root"], SPEC, expected_pass=["a-pass"])
    sb, _head = _make_sandbox(root["root"], SPEC, root["root"] / "manifest.json")
    (sb / "spec" / "changes" / SPEC / "design.md").unlink()
    agent = _make_mock_agent(root["root"])
    rc = _run_bare(root, ["--sandbox", sb, "--agent-bin", agent])
    assert rc == 1


# ── 基线残留盘点 _baseline_residue（fix-run-bare-untracked-collapse）──


def _make_bare_repo(root_dir, name):
    """R 组形态仓：git 仓只有一个不含 tracked spec/ 的患者提交。"""
    sb = root_dir / name
    sb.mkdir(parents=True)
    (sb / "README.md").write_text("patient repo\n", encoding="utf-8")
    _git(["init", "-q"], sb)
    _git(["add", "-A"], sb)
    _git(["-c", "user.email=t@t", "-c", "user.name=t",
          "commit", "-qm", "patient"], sb)
    return sb


def test_whitelisted_untracked_dir_not_residue(root):
    # R 组形态：spec/ 整目录未跟踪且仅含白名单内四件套 → 不判残留
    # （git 默认折叠输出 `?? spec/` 不匹配前缀会误判，-uall 逐文件放行）
    rb = root["rb"]
    sb = _make_bare_repo(root["root"], "bare-residue-clean")
    ch = sb / "spec" / "changes" / SPEC
    (ch / "specs").mkdir(parents=True)
    (ch / "tasks.md").write_text("- [ ] 1.1 实现\n", encoding="utf-8")
    (ch / "specs" / "s.md").write_text("## S\n", encoding="utf-8")
    off_tracked, off_untracked = rb._baseline_residue(sb, SPEC)
    assert off_tracked == []
    assert off_untracked == []


def test_stray_untracked_file_is_residue(root):
    # 越界文件：spec/stray.txt 在白名单外 → 判残留；白名单内文件不受牵连
    rb = root["rb"]
    sb = _make_bare_repo(root["root"], "bare-residue-stray")
    ch = sb / "spec" / "changes" / SPEC
    ch.mkdir(parents=True)
    (ch / "tasks.md").write_text("- [ ] 1.1 实现\n", encoding="utf-8")
    (sb / "spec" / "stray.txt").write_text("stray\n", encoding="utf-8")
    off_tracked, off_untracked = rb._baseline_residue(sb, SPEC)
    assert off_tracked == []
    assert off_untracked == ["spec/stray.txt"]


def test_missing_ruler_is_framework_error_rc1(root):
    # rulers/ 未产出该 spec 尺子 → 判定基建故障 = 基架信号 rc=1，记录仍落盘
    _make_sandbox(root["root"], SPEC, root["root"] / "manifest.json")
    sb = root["root"] / "sandboxes" / SPEC
    agent = _make_mock_agent(root["root"])
    rc = _run_bare(root, ["--sandbox", sb, "--agent-bin", agent])
    assert rc == 1
    rec = _last_record(root)
    assert rec["verdict"] == "framework-error"


def test_agent_command_shapes(root):
    rb = root["rb"]
    argv_claude = rb.agent_command("claude", "PROMPT", "claude", None)
    assert argv_claude[:3] == ["claude", "-p", "PROMPT"]
    assert "--output-format" in argv_claude and "json" in argv_claude
    argv_dsh = rb.agent_command("dsh", "PROMPT", "dsh", "m1")
    assert argv_dsh == ["dsh", "headless", "PROMPT", "--model", "m1"]


# ── 子进程环境自洽（fix-run-bare-sandbox-env 1.2）──────────────────


def test_child_env_has_is_sandbox_without_parent_var(root, monkeypatch):
    # 父 env 无 IS_SANDBOX（评测器从任意 shell 启动的形态）→ 子 env 仍含
    # IS_SANDBOX=1：显式设置而非依赖父环境继承
    assert _probe_child_is_sandbox(root, monkeypatch, None) == "1"


def test_child_env_overrides_parent_is_sandbox_value(root, monkeypatch):
    # 父 env 已有 IS_SANDBOX=0 也被子进程 env 显式覆盖为 "1"（不依赖继承）
    assert _probe_child_is_sandbox(root, monkeypatch, "0") == "1"


# ── rejudge 裸臂分支（tasks 3.1）────────────────────────────────────


def test_rejudge_consumes_bare_record(root):
    _make_ruler(root["root"], SPEC, expected_pass=["a-pass", "b-pass"])
    sb, _head = _make_sandbox(root["root"], SPEC, root["root"] / "manifest.json")
    agent = _make_mock_agent(root["root"])
    assert _run_bare(root, ["--sandbox", sb, "--agent-bin", agent]) == 0
    rec_path = sorted((root["root"] / "runs").glob(f"{SPEC}.bare_agent.*.json"))[-1]
    rr = root["rr"]
    rc = rr.cmd_rejudge(str(rec_path), root["fenixd"])
    assert rc == 0
    rj_path = rec_path.with_name(rec_path.name.replace(".json", ".rejudge.json"))
    rj = json.loads(rj_path.read_text(encoding="utf-8"))
    assert rj["rejudge_of"] == rec_path.stem
    assert rj["arm"] == "bare_agent" and rj["spec"] == SPEC
    assert rj["verdict"] == "pass"
    assert rj["ruler"]["status_source"] == "engine"   # 引擎直调来源
    assert rj["fake_fix"]["frozen_dir_tampered"] is False
    assert rj["scenario_results"]


def test_rejudge_rejects_unknown_record(run_cli, project_root):
    p = run_cli("run_replay.py", "--rejudge", "/nonexistent/run.json")
    assert p.returncode == 1
    assert "运行记录不存在" in p.stderr


# ── run_batch external 臂分派（tasks 2.2）──────────────────────────


def test_run_batch_arm_kind_lookup(root):
    rbatch = _load("run_batch_under_bare_test",
                   PROJECT_ROOT / "evaluation" / "run_batch.py")
    assert rbatch.arm_kind("bare_agent") == "external"
    assert rbatch.arm_kind("baseline") is None      # 常规重放臂
    assert rbatch.arm_kind("no-such-arm") is None   # 未知臂回落，由执行器显式失败


def test_run_batch_dry_run_accepts_bare_cell(run_cli, project_root, tmp_path):
    plan = tmp_path / "plan.json"
    plan.write_text(json.dumps({
        "name": "bare-dry", "cells": [
            {"spec": "some-spec", "arm": "bare_agent", "group": "S"}]}),
        encoding="utf-8")
    fd = tmp_path / "fenixd"
    fd.mkdir()
    p = run_cli("run_batch.py", "--plan", str(plan), "--fenixd-root", str(fd),
                "--dry-run")
    assert p.returncode == 0
    assert "some-spec.bare_agent" in p.stdout
