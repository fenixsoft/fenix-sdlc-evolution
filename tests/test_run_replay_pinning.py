"""run_replay.py 外科医生钉扎与 blocked 停靠的白盒用例（协议 v2.1 §1/§4）。

为何白盒：本套件主体是黑盒 CLI 契约（design D1），但「全臂 surgeon worktree
钉扎」与「blocked 连续停靠即收口」两条行为只在真实重放路径上可达——黑盒
套件禁止触达真实重放（design D3）。故此处以 importlib 按文件路径加载模块，
在 tmp 伪造的迷你 git 仓库上直接调用 ``prepare_surgeon`` / ``drive_daemon``，
模块级路径常量（SANDBOX_BASE / EVAL_ROOT）经 monkeypatch 重定向到 tmp，
零接触 /root/fenixd 与 evaluation/sandboxes。

锁定的契约：
- 冻结基点传入时，baseline / cfg / patch **全臂**的 surgeon 代码都来自钉扎到
  该提交的 detach worktree（主树 HEAD 漂移不影响），不再对非 patch 臂拒跑；
- 未传冻结基点（旧调用方）时 baseline 臂沿用主树检出；
- patch 臂在钉扎 worktree 上应用补丁；cfg 臂把覆盖深合并进沙箱 config；
- drive_daemon：blocked 连续达宽限 → 收口为有效结局（blocked_parked=True、
  timed_out=False）；中途离开 blocked 重新计时；宽限 ≤0 关闭该语义。
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
EVAL_DIR = PROJECT_ROOT / "evaluation"


def _load_module():
    spec = importlib.util.spec_from_file_location("run_replay_under_test", EVAL_DIR / "run_replay.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["eval_common"] = _load_common()
    spec.loader.exec_module(mod)
    return mod


def _load_common():
    spec = importlib.util.spec_from_file_location("eval_common", EVAL_DIR / "eval_common.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture
def rr(tmp_path, monkeypatch):
    mod = _load_module()
    monkeypatch.setattr(mod, "SANDBOX_BASE", tmp_path / "sandboxes")
    monkeypatch.setattr(mod, "EVAL_ROOT", tmp_path / "eval")
    (tmp_path / "eval" / "arms").mkdir(parents=True)
    return mod


def _git(cwd, *args):
    subprocess.run(["git", *args], cwd=str(cwd), check=True, capture_output=True)


def _make_fenixd(tmp_path: Path, with_patch_arm: bool = False):
    """迷你 fenixd 仓：两个提交（base / head），返回 (fenixd_root, base_commit)。"""
    repo = tmp_path / "fenixd"
    (repo / "core").mkdir(parents=True)
    (repo / "bin").mkdir()
    (repo / "agents").mkdir()
    (repo / "fenixd.py").write_text("print('fenixd')\n")
    (repo / "__init__.py").write_text("")
    (repo / "core" / "marker.py").write_text("VERSION = 'v1'\n")
    (repo / "core" / "__init__.py").write_text("")
    (repo / "bin" / "x.py").write_text("")
    (repo / "agents" / "a.md").write_text("agent v1\n")
    _git(repo, "init", "-q")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "add", "-A")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "base")
    base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(repo),
                          capture_output=True, text=True, check=True).stdout.strip()
    (repo / "core" / "marker.py").write_text("VERSION = 'v2'\n")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-am", "head")
    return repo, base


def _make_sandbox(tmp_path: Path, name="spec-a"):
    sb = tmp_path / "sandboxes" / name
    (sb / ".fenix").mkdir(parents=True)
    (sb / ".fenix" / "config.yaml").write_text("project:\n  root: .\n")
    return sb


def _surgeon_marker(sb: Path) -> str:
    """经沙箱 .fenix/core 软链读到的外科医生代码版本。"""
    return (sb / ".fenix" / "core" / "marker.py").read_text().strip()


def _registered_worktrees(repo: Path) -> list:
    out = subprocess.run(["git", "worktree", "list", "--porcelain"], cwd=str(repo),
                         capture_output=True, text=True, check=True).stdout
    return [l.split(" ", 1)[1] for l in out.splitlines() if l.startswith("worktree ")]


class TestSurgeonPinning:
    def test_baseline_pinned_despite_head_drift(self, rr, tmp_path):
        """HEAD 漂移离开冻结基点：baseline 不再拒跑，代码来自钉扎 worktree。"""
        repo, base = _make_fenixd(tmp_path)
        sb = _make_sandbox(tmp_path)
        info = rr.prepare_surgeon("baseline", {"description": "ctl"}, sb, repo, base)
        try:
            assert info["mechanism"] == "none"
            assert info["surgeon_base_commit"] == base
            checkout = Path(info["surgeon_checkout"])
            assert checkout.exists() and checkout != repo
            assert "v1" in _surgeon_marker(sb), "外科医生须钉扎在冻结基点而非主树 HEAD(v2)"
            assert (repo / "core" / "marker.py").read_text().strip() == "VERSION = 'v2'", \
                "主树检出不得被改动"
        finally:
            rr.remove_surgeon_worktree(info.get("surgeon_checkout"), repo)
        assert not checkout.exists()
        assert _registered_worktrees(repo) == [str(repo)], "收口后主仓不得残留 worktree 注册"

    def test_patch_arm_pinned_and_applied(self, rr, tmp_path):
        repo, base = _make_fenixd(tmp_path)
        # 在 base 上制作补丁：agents/a.md 追加一行（对齐 arms.yaml 制作说明的
        # 「精确替换 → git diff 导出 → 还原」流程）
        (repo / "agents" / "a.md").write_text("agent v1\n+ patched\n")
        diff = subprocess.run(["git", "diff"], cwd=str(repo), capture_output=True,
                              text=True, check=True).stdout
        _git(repo, "checkout", "--", "agents/a.md")
        (tmp_path / "eval" / "arms" / "p.patch").write_text(diff)
        sb = _make_sandbox(tmp_path)
        info = rr.prepare_surgeon(
            "agents_v2", {"patch": "p.patch"}, sb, repo, base)
        try:
            assert info["mechanism"] == "patch"
            checkout = Path(info["surgeon_checkout"])
            assert "patched" in (checkout / "agents" / "a.md").read_text()
            assert "patched" not in (repo / "agents" / "a.md").read_text(), "主树零接触"
            assert info["patch_sha256"] and len(info["patch_sha256"]) == 64
        finally:
            rr.remove_surgeon_worktree(info.get("surgeon_checkout"), repo)

    def test_cfg_arm_pinned_and_override_merged(self, rr, tmp_path):
        repo, base = _make_fenixd(tmp_path)
        (tmp_path / "eval" / "arms" / "c.cfg").write_text("gates:\n  spec_review_mode: never\n")
        sb = _make_sandbox(tmp_path)
        info = rr.prepare_surgeon(
            "vanilla", {"config_overrides": "c.cfg"}, sb, repo, base)
        try:
            assert info["mechanism"] == "cfg"
            assert "v1" in _surgeon_marker(sb), "cfg 臂同样钉扎冻结基点"
            import yaml
            cfg = yaml.safe_load((sb / ".fenix" / "config.yaml").read_text())
            assert cfg["gates"]["spec_review_mode"] == "never"
            assert cfg["gates"]["approve_mode"] == "manual", "卫生覆盖仍生效"
            # 覆盖写盘前的备份此时在场（由 cmd_replay 收口阶段清理，不在本函数）
            assert Path(info["config_backup"]).exists()
        finally:
            rr.remove_surgeon_worktree(info.get("surgeon_checkout"), repo)

    def test_parallel_same_arm_cells_get_distinct_worktrees(self, rr, tmp_path):
        """同臂两格同秒起步（run_batch 并行）：worktree 路径须含患者名而互不相同。

        回归 12-14 重冒烟：秒级时间戳目录撞名 → 后到者 add 失败，其失败清理 rmtree
        掉先到者的检出 → 两格双双「No module named 'core'」。
        """
        repo, base = _make_fenixd(tmp_path)
        sb1, sb2 = _make_sandbox(tmp_path, "spec-a"), _make_sandbox(tmp_path, "spec-b")
        i1 = rr.prepare_surgeon("baseline", {}, sb1, repo, base)
        i2 = rr.prepare_surgeon("baseline", {}, sb2, repo, base)
        try:
            assert i1["surgeon_checkout"] != i2["surgeon_checkout"]
            assert Path(i1["surgeon_checkout"]).exists() and Path(i2["surgeon_checkout"]).exists()
            assert "v1" in _surgeon_marker(sb1) and "v1" in _surgeon_marker(sb2)
        finally:
            rr.remove_surgeon_worktree(i1.get("surgeon_checkout"), repo)
            rr.remove_surgeon_worktree(i2.get("surgeon_checkout"), repo)
        assert _registered_worktrees(repo) == [str(repo)]

    def test_legacy_without_base_commit_uses_main_tree(self, rr, tmp_path):
        """旧调用方（base_commit=None）：baseline 臂沿用主树检出，不建 worktree。"""
        repo, _base = _make_fenixd(tmp_path)
        sb = _make_sandbox(tmp_path)
        info = rr.prepare_surgeon("baseline", {}, sb, repo, None)
        assert "v2" in _surgeon_marker(sb)
        assert not info.get("surgeon_checkout")
        assert _registered_worktrees(repo) == [str(repo)]


def test_read_spec_state_parses_null_literal_as_none(rr, tmp_path):
    """STATE.md 的 ``- error: null`` 须解析为 None（回归：字符串 "null" 为真值 → 误停靠/误熔断）。"""
    sb = tmp_path / "sb"
    (sb / ".fenix").mkdir(parents=True)
    (sb / ".fenix" / "STATE.md").write_text(
        "### s\n- status: testing\n- error: null\n- rounds: 2\n", encoding="utf-8")
    e = rr.read_spec_state(sb, "s")
    assert e["error"] is None and e["status"] == "testing" and e["rounds"] == "2"


class _FakeTime:
    """monotonic 每次 +10s（对齐轮询间隔）、sleep 空转——drive_daemon 秒级跑完。"""

    def __init__(self):
        self.t = 1000.0

    def monotonic(self):
        self.t += 10.0
        return self.t

    def sleep(self, _s):
        return None

    def strftime(self, fmt, *_a):
        return "1970-01-01T00:00:00Z"


def _write_state(sb: Path, spec: str, status: str, error: str = "null"):
    (sb / ".fenix" / "STATE.md").write_text(
        f"### {spec}\n- status: {status}\n- error: {error}\n")


class TestBlockedParking:
    def _sandbox_with_fake_daemon(self, tmp_path, status: str, error: str = "null"):
        """沙箱 + 假 daemon（只睡眠）：STATE.md 由用例预写，消除「daemon 尚未写
        状态就被首个轮询读到空」的竞态——被测对象是轮询判定逻辑，不是 daemon。"""
        sb = tmp_path / "sandboxes" / "spec-b"
        (sb / ".fenix").mkdir(parents=True)
        (sb / ".fenix" / "fenixd.py").write_text("import time\ntime.sleep(60)\n")
        _write_state(sb, "spec-b", status, error)
        return sb

    def test_blocked_persisting_past_grace_parks_as_valid_outcome(self, rr, tmp_path, monkeypatch):
        sb = self._sandbox_with_fake_daemon(tmp_path, "blocked", error="env")
        fake = _FakeTime()
        monkeypatch.setattr(rr, "time", fake)
        stats, timed_out = rr.drive_daemon(sb, "spec-b", 3600, tmp_path / "d.log", 600)
        assert timed_out is False
        assert stats["blocked_parked"] is True
        assert stats["final_status"] == "blocked"
        assert stats["error"] == "env"

    def test_blocked_below_grace_still_times_out(self, rr, tmp_path, monkeypatch):
        sb = self._sandbox_with_fake_daemon(tmp_path, "blocked")
        monkeypatch.setattr(rr, "time", _FakeTime())
        # 宽限 3600s = 整格超时：blocked 永不先于超时触发停靠
        stats, timed_out = rr.drive_daemon(sb, "spec-b", 3600, tmp_path / "d.log", 3600)
        assert timed_out is True and stats["blocked_parked"] is False

    def test_grace_disabled_keeps_old_semantics(self, rr, tmp_path, monkeypatch):
        sb = self._sandbox_with_fake_daemon(tmp_path, "blocked")
        monkeypatch.setattr(rr, "time", _FakeTime())
        stats, timed_out = rr.drive_daemon(sb, "spec-b", 600, tmp_path / "d.log", 0)
        assert timed_out is True and stats["blocked_parked"] is False

    def test_escalated_testing_with_error_parks(self, rr, tmp_path, monkeypatch):
        """testing 态带 error（框架已呼叫 admin，沙箱无人介入）持续达宽限 → 停靠收口。

        P1 实证：v2-run-stream-modal 停在「全场景同因失败…已呼叫 admin」直至格超时被记
        infra 并触发整格重跑。同形态但 error 为 null（judge 循环中）不得停靠。
        """
        sb = self._sandbox_with_fake_daemon(tmp_path, "testing", error="全场景同因失败，已呼叫 admin")
        fake = _FakeTime()
        monkeypatch.setattr(rr, "time", fake)
        stats, timed_out = rr.drive_daemon(sb, "spec-b", 7200, tmp_path / "d.log", 600)
        assert timed_out is False and stats["blocked_parked"] is True
        assert stats["parked_reason"] == "escalated" and stats["final_status"] == "testing"
        # error 为 null 的 testing：不停靠，直到超时
        _write_state(sb, "spec-b", "testing", "null")
        fake = _FakeTime()
        monkeypatch.setattr(rr, "time", fake)
        stats, timed_out = rr.drive_daemon(sb, "spec-b", 600, tmp_path / "d2.log", 600)
        assert timed_out is True and stats["blocked_parked"] is False

    def test_done_status_wins_immediately(self, rr, tmp_path, monkeypatch):
        sb = self._sandbox_with_fake_daemon(tmp_path, "done")
        fake = _FakeTime()
        monkeypatch.setattr(rr, "time", fake)
        stats, timed_out = rr.drive_daemon(sb, "spec-b", 3600, tmp_path / "d.log", 600)
        assert timed_out is False and stats["final_status"] == "done"
        assert fake.t < 1000 + 6 * 10, "done 须在首个轮询即收口，不空等宽限"
