"""l2_derive.py / l2_validate.py 黑盒 CLI 契约用例。

SPEC: add-l2-featurebench-derivation（T4.1）。锁定契约：
- fixture 派生：对 tests/fixtures/l2_mini_repo/ 种子组装的迷你仓（pytest
  tmp 内真实 git 历史）运行派生 → 产出恰好 1 个任务包且 manifest 记录
  family（spec「任务派生 / fixture 派生」场景）；
- 三端验证：对派生任务运行验证 → 三项全 true、rc=0（spec「自洽验证 /
  验证通过」场景）；篡改包（base==reference）→ invalid 标记 + rc=3 +
  判定记录落盘 valid=false（spec「任一 false 则任务标 invalid」口径）；
- 入参契约：缺 --repo 走 argparse rc=2、任务目录不存在 rc=1 基架错误、
  --validate 自检模式 rc=0 且不触发派生/验证。

禁触清单遵守（tests/ 准入标准）：不触网络（迷你仓本地 clone）、真实上游
仓不进场；夹具样本自造于 pytest tmp（迷你仓 + 任务包全部 iso_dir 内）；
单用例墙钟 10s 量级（派生/验证各 4-7 次 pytest，均为 7 测试微仓）。
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest

from conftest import PROJECT_ROOT

FIXTURE = PROJECT_ROOT / "tests" / "fixtures" / "l2_mini_repo"

# ---- 迷你仓源码种子（脚手架，非交付物；测试文件种子在 fixture 目录）----

MINI_INIT = ""
MINI_README = "# l2-mini\n\n最小可派生示例仓（两特性演进，见 fixture README）。\n"

MINI_TEXT_V1 = '''"""文本规整工具（c1：仅 normalize）。"""


def normalize(s):
    """折叠空白并去首尾。"""
    return " ".join(s.split())
'''

MINI_TEXT_V2 = MINI_TEXT_V1 + '''

def slugify(s):
    """转 slug：空白折叠、转小写、空格转连字符。"""
    return normalize(s).lower().replace(" ", "-")
'''

MINI_TABLE = '''"""简易表格渲染（第二特性）。"""


def simple_table(rows, headers):
    """两列制表：表头 + 数据行，竖线分隔。"""
    lines = [" | ".join(headers)]
    for r in rows:
        lines.append(" | ".join(str(c) for c in r))
    return "\\n".join(lines)
'''


def _git(root: Path, *args: str) -> str:
    proc = subprocess.run(["git", *args], cwd=str(root), check=True,
                          capture_output=True, text=True)
    return proc.stdout.strip()


def _put(root: Path, rel: str, content: str):
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")


def build_mini_repo(root: Path) -> str:
    """按 fixture README 演进表组装迷你仓（c1..c4），返回 HEAD sha。"""
    if root.exists():
        subprocess.run(["rm", "-rf", str(root)], check=True)
    root.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(root)], check=True)

    def commit(msg: str):
        _git(root, "add", "-A")
        _git(root, "-c", "user.name=t", "-c", "user.email=t@t",
             "commit", "-q", "-m", msg)

    _put(root, "README.md", MINI_README)
    _put(root, "l2_mini/__init__.py", MINI_INIT)
    _put(root, "l2_mini/text.py", MINI_TEXT_V1)
    _put(root, "tests/test_sample.py",
         (FIXTURE / "test_sample_base.py").read_text(encoding="utf-8"))
    _put(root, "tests/test_stable.py",
         (FIXTURE / "test_stable.py").read_text(encoding="utf-8"))
    commit("c1: normalize + 基础测试")
    _put(root, "l2_mini/text.py", MINI_TEXT_V2)
    commit("c2: text.slugify 特性实现")
    _put(root, "l2_mini/table.py", MINI_TABLE)
    commit("c3: table.simple_table 特性实现")
    _put(root, "tests/test_sample.py",
         (FIXTURE / "test_sample.py").read_text(encoding="utf-8"))
    commit("c4: slugify/table 行为测试补齐")
    return _git(root, "rev-parse", "HEAD")


# ---------------------------------------------------------------------------
# spec 场景：fixture 派生 + 验证通过
# ---------------------------------------------------------------------------

def test_fixture_derive_one_task_and_validate_pass(run_cli, iso_dir):
    head = build_mini_repo(iso_dir / "mini_repo")
    out = iso_dir / "out"

    # 派生：恰好 1 个任务包，manifest 记录 family
    p = run_cli("l2_derive.py", "--repo", str(iso_dir / "mini_repo"),
                "--out", str(out), "--timeout", "30",
                "--manifest", str(iso_dir / "manifest.json"))
    assert p.returncode == 0, f"derive rc={p.returncode}: {p.stderr[-400:]}"
    summary = json.loads(p.stdout)
    assert summary["derived"] == ["l2a-01"], summary
    pkg = out / "l2a-01"
    for fname in ("task.md", "hidden_tests.py", "p2p_tests.py"):
        assert (pkg / fname).is_file(), f"任务包缺 {fname}"
    task_md = (pkg / "task.md").read_text(encoding="utf-8")
    assert head in task_md, "task.md 须附 reference 提交锚点"
    assert "<!-- l2-task-meta" in task_md, "机器可读 meta 块缺失"
    manifest = json.loads((iso_dir / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["valid_count"] == 1
    assert manifest["tasks"][0]["family"] in (
        "web", "api", "cli", "library", "migration", "cross-module")

    # 三端验证：三项全 true（spec「验证通过」场景）
    v = run_cli("l2_validate.py", "--tasks", str(out),
                "--repo", str(iso_dir / "mini_repo"),
                "--results", str(iso_dir / "results"))
    assert v.returncode == 0, f"validate rc={v.returncode}: {v.stderr[-400:]}"
    vsum = json.loads(v.stdout)
    assert vsum["valid"] == ["l2a-01"] and vsum["invalid"] == []
    rec = json.loads((iso_dir / "results" / "l2a-01.json").read_text(
        encoding="utf-8"))
    assert rec["valid"] is True
    assert all(rec["checks"].values()), rec["checks"]


# ---------------------------------------------------------------------------
# spec 场景：任一 false → invalid 标记 + 不入 manifest（rc=3）
# ---------------------------------------------------------------------------

def test_validate_invalid_package_marked_rc3(run_cli, iso_dir):
    head = build_mini_repo(iso_dir / "mini_repo")
    # 手工任务包（跳过派生器，直构判定材料）：base==reference 篡改 →
    # hidden 测试在 base 上全过 → base_fail=false → invalid
    pkg = iso_dir / "tasks" / "l2a-01"
    pkg.mkdir(parents=True)
    (pkg / "hidden_tests.py").write_text(
        (FIXTURE / "test_sample.py").read_text(encoding="utf-8"),
        encoding="utf-8")
    (pkg / "p2p_tests.py").write_text(
        (FIXTURE / "test_stable.py").read_text(encoding="utf-8"),
        encoding="utf-8")
    meta = {
        "task_id": "l2a-01", "repo": str(iso_dir / "mini_repo"),
        "repo_name": "mini", "ref": "HEAD", "pinned_commit": head,
        "base_commit": head, "reference_commit": head, "span_commits": 1,
        "hidden_test_path": "tests/test_sample.py",
        "p2p_test_path": "tests/test_stable.py",
        "hidden_test_count": 6, "p2p_test_count": 1,
        "hidden_test_ids": [], "added_tests": [], "slice_files": [],
        "family": "library", "family_source": "operator",
        "difficulty": "easy", "derived_at": "1970-01-01T00:00:00Z",
        "deriver": "hand-crafted-for-contract-test",
    }
    (pkg / "task.md").write_text(
        "# l2a-01：篡改契约用例\n\n<!-- l2-task-meta\n"
        + json.dumps(meta, ensure_ascii=False, indent=2) + "\n-->\n",
        encoding="utf-8")

    v = run_cli("l2_validate.py", "--tasks", str(iso_dir / "tasks"),
                "--repo", str(iso_dir / "mini_repo"),
                "--results", str(iso_dir / "results"))
    assert v.returncode == 3, f"invalid 任务应 rc=3: {v.stderr[-400:]}"
    vsum = json.loads(v.stdout)
    assert vsum["invalid"] == ["l2a-01"] and vsum["valid"] == []
    rec = json.loads((iso_dir / "results" / "l2a-01.json").read_text(
        encoding="utf-8"))
    assert rec["valid"] is False
    assert rec["checks"]["base_fail"] is False


# ---------------------------------------------------------------------------
# 入参契约：argparse rc=2 / 基架错误 rc=1 / --validate 自检 rc=0
# ---------------------------------------------------------------------------

def test_contract_missing_args_and_selfcheck(run_cli, iso_dir):
    p = run_cli("l2_derive.py")  # 缺 --repo
    assert p.returncode == 2, "缺 required 参数走 argparse 标准 error（rc=2）"
    assert "--repo" in p.stderr
    assert p.stdout == "", "入参契约层失败不得产出任何派生产物"

    v = run_cli("l2_validate.py", "--tasks", str(iso_dir / "nope"))
    assert v.returncode == 1, "任务包目录不存在 → 基架错误（rc=1）"
    assert "基架错误" in v.stderr

    d = run_cli("l2_derive.py", "--validate", "--out", str(iso_dir))
    assert d.returncode == 0, f"derive --validate rc={d.returncode}"
    assert json.loads(d.stdout)["validate"] == "ok"

    w = run_cli("l2_validate.py", "--validate", "--tasks", str(iso_dir))
    assert w.returncode == 0, f"validate --validate rc={w.returncode}"
    assert json.loads(w.stdout)["validate"] == "ok"
