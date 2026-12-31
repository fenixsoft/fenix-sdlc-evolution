"""benchmark_audit.py 黑盒 CLI 契约用例（SPEC add-benchmark-audit-cadence 任务 1.3）。

覆盖 specs/benchmark-audit/spec.md 两场景：
  (a) 损坏检出——fixture 1 卡隐藏测试在参考实现上失败 → ``action: repair``
      且报告计数 +1（``summary.repair == 1``）；
  (b) 阈值触发——fixture 30 卡中 4 卡需修复（≈13.3% > 10% 阈）→
      ``needs_attention: true``。

夹具纪律：迷你卡在 tmp_path 内**程序化生成**（先例 tests/test_l2b_validate.py
与 tests/fixtures/metrics_v3 的「用例自造、不依赖实库」纪律），卡结构对齐
``data/l2b/cards/*/card.yaml``（六件齐全：spec.md / hidden_tests.py /
nfr_tests.py / reference.tar / card.yaml / reference_spec.md；card.yaml 必含
id / family / tier / title / req_ids / nfr / iso5055_baseline）；reference.tar
用 tarfile 现场打包，不新增 data/ 交付清单文件、不依赖 data/l2b 实库内容。
可解性复验的「独立 agent」以 tmp 内确定性替身脚本模拟（--solve-cmd 派发），
零网络、零模型调用。

退出码契约：0 健康 / 3 判定不过（存在 repair/retire/unsolvable 条目或
needs_attention）/ 1 基架错误。
"""

from __future__ import annotations

import json
import tarfile
from pathlib import Path

import pytest

SCHEMA_PATH = Path(__file__).resolve().parents[1] / "evaluation" / "reports" / "benchmark_audit_schema.json"

# ---------------------------------------------------------------------------
# 迷你卡夹具（程序化生成，卡结构与 data/l2b/cards 一致）
# ---------------------------------------------------------------------------

IMPL_SOURCE = "def add(a, b):\n    return a + b\n"

NFR_SOURCE = '''"""fixture 迷你卡 NFR 测试（--emit-baseline / 默认模式两段契约）。"""
import json, os, sys, time
from mini_calc import add


def measure():
    t0 = time.perf_counter()
    for _ in range(200):
        add(1, 2)
    return (time.perf_counter() - t0) * 1000


def main():
    if "--emit-baseline" in sys.argv:
        print(json.dumps({"smell_density_per_kloc": 0.0, "security_violations": 0,
                          "workload_ms": measure()}))
        return 0
    base = json.loads(os.environ["L2B_NFR_BASELINE"])
    ok = measure() <= max(base["workload_ms"] * 5.0, base["workload_ms"] + 200.0)
    print(json.dumps({"nfr_pass": ok, "reason": "" if ok else "性能超预算"}))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
'''


def _hidden_source(sum_assert: int, drop_covers: bool) -> str:
    """隐藏测试源码；broken 时断言与参考实现行为相悖（sum_assert=4，参考返回 3）。"""
    return (
        '"""fixture 迷你卡隐藏测试。"""\n'
        "import sys\n"
        "from mini_calc import add\n"
        "CASES = []\n"
        "def check(name, req, fn):\n"
        "    try:\n"
        "        fn()\n"
        "        CASES.append((name, True))\n"
        "    except Exception:\n"
        "        CASES.append((name, False))\n"
        "def t_sum():\n"
        f"    assert add(1, 2) == {sum_assert}\n"
        "def t_zero():\n"
        "    assert add(0, 5) == 5\n"
        "def main():\n"
        + (
            '    check("和", "REQ-1", t_sum)\n'  # 尺子无效变体：抹掉 covers 注解
            if drop_covers
            else '    check("和", "REQ-1", t_sum)  # covers: REQ-1\n'
        )
        + '    check("零元", "REQ-2", t_zero)  # covers: REQ-2\n'
        "    for name, ok in CASES:\n"
        '        print(("PASS" if ok else "FAIL"), name)\n'
        "    passed = sum(1 for _, ok in CASES if ok)\n"
        '    print("SUMMARY passed=%d failed=%d" % (passed, len(CASES) - passed))\n'
        "    return 1 if any(not ok for _, ok in CASES) else 0\n"
        'if __name__ == "__main__":\n'
        "    sys.exit(main())\n"
    )


def make_card(cards_root: Path, card_id: str, *, broken: bool = False,
              corrupt_tar: bool = False, drop_covers: bool = False) -> Path:
    """编程构造六件迷你卡；reference.tar 现场打包，不污染 data/ 实库。"""
    card_dir = cards_root / card_id
    card_dir.mkdir(parents=True)
    if corrupt_tar:
        (card_dir / "reference.tar").write_bytes(b"this is not a tar archive")
    else:
        impl = card_dir / "_staging_impl.py"
        impl.write_text(IMPL_SOURCE, encoding="utf-8")
        with tarfile.open(str(card_dir / "reference.tar"), "w") as tf:
            tf.add(str(impl), arcname="mini_calc.py")
        impl.unlink()
    (card_dir / "hidden_tests.py").write_text(
        _hidden_source(4 if broken else 3, drop_covers), encoding="utf-8"
    )
    (card_dir / "nfr_tests.py").write_text(NFR_SOURCE, encoding="utf-8")
    (card_dir / "spec.md").write_text(
        "# 测试迷你卡\n\n- REQ-1 add(1,2) 返回 3\n- REQ-2 add(0,5) 返回 5\n",
        encoding="utf-8",
    )
    (card_dir / "reference_spec.md").write_text(
        "# 参考规格（金标对照）\n\nadd 返回两参之和。\n", encoding="utf-8"
    )
    (card_dir / "card.yaml").write_text(
        f"id: {card_id}\n"
        "family: lib\n"
        "tier: low\n"
        "title: 测试迷你卡\n"
        "req_ids: [REQ-1, REQ-2]\n"
        "nfr:\n"
        "  smell_density_max_ratio: 1.5\n"
        "  security_violations_max: 0\n"
        "  workload_time_ratio: 5.0\n"
        "iso5055_baseline:\n"
        "  security:\n"
        "    critical_findings: 0\n"
        "  maintainability:\n"
        "    smell_density_per_kloc: 0.0\n",
        encoding="utf-8",
    )
    return card_dir


def run_audit(run_cli, cards_root: Path, out_dir: Path, *extra: str):
    """驱动审计 CLI（cwd=项目根，环境继承——conftest run_cli 契约）。"""
    return run_cli(
        "benchmark_audit.py", "--cards", str(cards_root),
        "--out-dir", str(out_dir), "--quarter", "2026-Q4", *extra,
    )


def load_report(out_dir: Path) -> dict:
    return json.loads((out_dir / "health.json").read_text(encoding="utf-8"))


# 可解性复验的确定性 agent 替身：--solve-cmd 模板派发（零网络零模型）
SOLVER_GOOD = '''"""完美 agent 替身：解包 reference.tar 作为解题产物。"""
import argparse
import tarfile
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("--card")
p.add_argument("--out")
a = p.parse_args()
ws = Path(a.out)
ws.mkdir(parents=True, exist_ok=True)
with tarfile.open(str(Path(a.card) / "reference.tar")) as tf:
    tf.extractall(str(ws))
print("solved")
'''

SOLVER_WRONG = '''"""解题失败替身：产出行为错误的实现（隐藏测试判不过）。"""
import argparse
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("--card")
p.add_argument("--out")
a = p.parse_args()
ws = Path(a.out)
ws.mkdir(parents=True, exist_ok=True)
(ws / "mini_calc.py").write_text("def add(a, b):\\n    return a - b\\n", encoding="utf-8")
print("solved (wrong)")
'''


# ---------------------------------------------------------------------------
# 场景 (a)：损坏检出
# ---------------------------------------------------------------------------


def test_scenario_corruption_detected(run_cli, iso_dir):
    """1 卡隐藏测试在参考实现上失败 → action: repair 且报告计数 +1。"""
    cards = iso_dir / "cards"
    cards.mkdir()
    make_card(cards, "lib-01", broken=True)
    out = iso_dir / "out"

    proc = run_audit(run_cli, cards, out)

    assert proc.returncode == 3, proc.stdout + proc.stderr
    report = load_report(out)
    assert report["schema"] == "benchmark-audit/1"
    assert len(report["tasks"]) == 1
    task = report["tasks"][0]
    assert task["action"] == "repair"
    assert report["summary"]["repair"] == 1  # 报告计数 +1
    assert task["checks"]["hidden_tests_green"]["status"] == "fail"
    assert task["checks"]["hidden_tests_green"]["total"] == 2
    assert "隐藏测试未全绿" in task["checks"]["hidden_tests_green"]["reason"]
    assert any("隐藏测试" in r for r in task["reasons"])
    assert "REPAIR" in proc.stdout


# ---------------------------------------------------------------------------
# 场景 (b)：阈值触发
# ---------------------------------------------------------------------------


def test_scenario_threshold_30_cards_4_broken(run_cli, iso_dir):
    """30 卡中 4 卡需修复（≈13.3% > 10% 阈）→ needs_attention: true。"""
    cards = iso_dir / "cards"
    cards.mkdir()
    for i in range(1, 31):
        make_card(cards, f"lib-{i:02d}", broken=(i <= 4))
    out = iso_dir / "out"

    proc = run_audit(run_cli, cards, out)

    assert proc.returncode == 3, proc.stdout + proc.stderr
    report = load_report(out)
    s = report["summary"]
    assert s["total"] == 30
    assert s["repair"] == 4
    assert s["ok"] == 26
    assert s["action_ratio"] == round(4 / 30, 4)  # ≈0.1333
    assert s["threshold"] == 0.10
    assert s["needs_attention"] is True
    broken_ids = sorted(t["id"] for t in report["tasks"] if t["action"] == "repair")
    assert broken_ids == ["lib-01", "lib-02", "lib-03", "lib-04"]


def test_threshold_not_triggered_below_band(run_cli, iso_dir):
    """对照：1/30 ≈ 3.3% ≤ 10% → needs_attention 不触发（但退出码仍 3）。"""
    cards = iso_dir / "cards"
    cards.mkdir()
    for i in range(1, 31):
        make_card(cards, f"lib-{i:02d}", broken=(i == 1))
    out = iso_dir / "out"

    proc = run_audit(run_cli, cards, out)

    assert proc.returncode == 3
    s = load_report(out)["summary"]
    assert s["repair"] == 1
    assert s["action_ratio"] == round(1 / 30, 4)
    assert s["needs_attention"] is False


# ---------------------------------------------------------------------------
# 健康池 / 退出码 / 容错契约
# ---------------------------------------------------------------------------


def test_healthy_pool_exit_zero(run_cli, iso_dir):
    """全绿池 → exit 0，needs_attention false，四检查 pass/skipped 如实。"""
    cards = iso_dir / "cards"
    cards.mkdir()
    make_card(cards, "lib-01")
    make_card(cards, "lib-02")
    out = iso_dir / "out"

    proc = run_audit(run_cli, cards, out)

    assert proc.returncode == 0, proc.stdout + proc.stderr
    report = load_report(out)
    assert report["summary"]["needs_attention"] is False
    assert report["summary"]["ok"] == 2
    for t in report["tasks"]:
        assert t["action"] == "ok"
        assert t["checks"]["image_buildable"]["status"] == "pass"
        assert t["checks"]["hidden_tests_green"]["status"] == "pass"
        assert t["checks"]["ruler_valid"]["status"] == "pass"
        # 未提供 --solve-cmd：可解性整段 skipped，如实留痕不计分母
        assert t["checks"]["solvability"]["status"] == "skipped"
    assert report["summary"]["solvability"]["mode"] == "skipped"
    assert "--solve-cmd" in report["summary"]["solvability"]["skip_reason"]


def test_retire_on_corrupt_reference_tar(run_cli, iso_dir):
    """镜像级损坏（reference.tar 不可解包）→ action: retire、隐藏检查 skipped。"""
    cards = iso_dir / "cards"
    cards.mkdir()
    make_card(cards, "lib-bad", corrupt_tar=True)
    out = iso_dir / "out"

    proc = run_audit(run_cli, cards, out)

    assert proc.returncode == 3, proc.stdout + proc.stderr
    report = load_report(out)
    task = report["tasks"][0]
    assert task["action"] == "retire"
    assert report["summary"]["retire"] == 1
    assert task["checks"]["image_buildable"]["status"] == "fail"
    assert "解包失败" in task["checks"]["image_buildable"]["reason"]
    assert task["checks"]["hidden_tests_green"]["status"] == "skipped"


def test_ruler_invalid_missing_coverage(run_cli, iso_dir):
    """尺子无效（# covers: 注解缺 REQ-1）→ ruler_valid fail、uncovered 上报、repair。"""
    cards = iso_dir / "cards"
    cards.mkdir()
    make_card(cards, "lib-noruler", drop_covers=True)
    out = iso_dir / "out"

    proc = run_audit(run_cli, cards, out)

    assert proc.returncode == 3, proc.stdout + proc.stderr
    task = load_report(out)["tasks"][0]
    assert task["checks"]["ruler_valid"]["status"] == "fail"
    assert task["checks"]["ruler_valid"]["uncovered"] == ["REQ-1"]
    assert task["action"] == "repair"
    # 镜像与隐藏测试本身没坏：损坏在尺子面
    assert task["checks"]["image_buildable"]["status"] == "pass"
    assert task["checks"]["hidden_tests_green"]["status"] == "pass"


def test_scaffold_error_missing_pool(run_cli, iso_dir):
    """池目录缺失 → 基架错误退出码 1 + stderr 关键词。"""
    proc = run_cli(
        "benchmark_audit.py", "--cards", str(iso_dir / "nope"),
        "--out-dir", str(iso_dir / "out"),
    )
    assert proc.returncode == 1
    assert "卡目录不存在" in proc.stderr


# ---------------------------------------------------------------------------
# 可解性复验（--solve-cmd 确定性替身派发）
# ---------------------------------------------------------------------------


def test_solvability_dispatch_pass(run_cli, iso_dir):
    """独立 agent 替身从文本解题 → 抽样派发、隐藏测试盲注入复跑全过。"""
    cards = iso_dir / "cards"
    cards.mkdir()
    make_card(cards, "lib-01")
    make_card(cards, "lib-02")
    solver = iso_dir / "solver_good.py"
    solver.write_text(SOLVER_GOOD, encoding="utf-8")
    out = iso_dir / "out"
    solve_cmd = "python3 " + str(solver) + " --card {card_dir} --out {workspace}"

    proc = run_audit(run_cli, cards, out, "--sample-ratio", "1.0", "--solve-cmd", solve_cmd)

    assert proc.returncode == 0, proc.stdout + proc.stderr
    s = load_report(out)["summary"]
    assert s["solvability"]["mode"] == "dispatched"
    assert s["solvability"]["dispatched"] == 2
    assert s["solvability"]["passed"] == 2
    assert s["solvability"]["failed"] == 0
    for t in load_report(out)["tasks"]:
        assert t["checks"]["solvability"]["status"] == "pass"


def test_solvability_fail_marks_unsolvable(run_cli, iso_dir):
    """解题产物隐藏测试不过 → action: unsolvable、计数入分母。"""
    cards = iso_dir / "cards"
    cards.mkdir()
    make_card(cards, "lib-01")
    solver = iso_dir / "solver_wrong.py"
    solver.write_text(SOLVER_WRONG, encoding="utf-8")
    out = iso_dir / "out"
    solve_cmd = "python3 " + str(solver) + " --card {card_dir} --out {workspace}"

    proc = run_audit(run_cli, cards, out, "--sample-ratio", "1.0", "--solve-cmd", solve_cmd)

    assert proc.returncode == 3, proc.stdout + proc.stderr
    report = load_report(out)
    task = report["tasks"][0]
    assert task["action"] == "unsolvable"
    assert report["summary"]["unsolvable"] == 1
    assert report["summary"]["solvability"]["failed"] == 1
    assert task["checks"]["solvability"]["status"] == "fail"
    # 静态三检查本身全过：损坏只被可解性复验抓出
    assert task["checks"]["hidden_tests_green"]["status"] == "pass"


def test_sample_determinism(run_cli, iso_dir):
    """同种子 + 同池 → 抽样清单逐字节一致（sha256 排名口径）。"""
    cards = iso_dir / "cards"
    cards.mkdir()
    for i in range(1, 11):
        make_card(cards, f"lib-{i:02d}")
    solver = iso_dir / "solver_good.py"
    solver.write_text(SOLVER_GOOD, encoding="utf-8")
    solve_cmd = "python3 " + str(solver) + " --card {card_dir} --out {workspace}"

    outs = []
    for n in ("out1", "out2"):
        proc = run_audit(run_cli, cards, iso_dir / n,
                         "--sample-ratio", "0.3", "--seed", "audit-seed-x",
                         "--solve-cmd", solve_cmd)
        assert proc.returncode == 0, proc.stdout + proc.stderr
        outs.append(load_report(iso_dir / n)["summary"]["solvability"])

    assert outs[0]["sampled"] == outs[1]["sampled"]
    assert len(outs[0]["sampled"]) == 3  # round(10 × 0.3)


def test_sample_ratio_zero_skips(run_cli, iso_dir):
    """比例 ≤0 → 可解性跳过并留痕，其余检查照常。"""
    cards = iso_dir / "cards"
    cards.mkdir()
    make_card(cards, "lib-01")
    out = iso_dir / "out"

    proc = run_audit(run_cli, cards, out, "--sample-ratio", "0")

    assert proc.returncode == 0, proc.stdout + proc.stderr
    s = load_report(out)["summary"]["solvability"]
    assert s["mode"] == "skipped"
    assert "0" in s["skip_reason"]


# ---------------------------------------------------------------------------
# 自检模式 / 报告渲染 / schema 同步
# ---------------------------------------------------------------------------


def test_self_check_mode(run_cli):
    """--self-check：内置迷你卡全流程自检，不依赖 data/l2b。"""
    proc = run_cli("benchmark_audit.py", "--self-check")
    assert proc.returncode == 0, proc.stdout + proc.stderr
    assert "self-check: PASS" in proc.stdout


def test_report_md_rendered_without_leftovers(run_cli, iso_dir):
    """report.md 按模板渲染：无残留占位符、关键结论行在场。"""
    cards = iso_dir / "cards"
    cards.mkdir()
    make_card(cards, "lib-01", broken=True)
    out = iso_dir / "out"

    proc = run_audit(run_cli, cards, out)

    assert proc.returncode == 3
    md = (out / "report.md").read_text(encoding="utf-8")
    assert "{{" not in md  # 模板占位符全部填充
    assert "# 基准腐化审计报告 — 2026-Q4" in md
    assert "needs_attention" in md
    assert "lib-01" in md


def test_health_json_matches_schema(run_cli, iso_dir):
    """health.json 与 benchmark_audit_schema.json 同步（含损坏与可解性字段面）。"""
    jsonschema = pytest.importorskip("jsonschema", reason="jsonschema 未安装时跳过 schema 同步校验")
    cards = iso_dir / "cards"
    cards.mkdir()
    make_card(cards, "lib-ok")
    make_card(cards, "lib-bad", broken=True)
    out = iso_dir / "out"

    proc = run_audit(run_cli, cards, out)

    assert proc.returncode == 3
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    report = load_report(out)
    jsonschema.validate(report, schema)  # 不抛即通过
    assert report["tasks"][0]["action"] in {"ok", "repair", "retire", "unsolvable"}
