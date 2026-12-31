"""l2b_validate.py 黑盒 CLI 契约用例（SPEC author-l2-greenfield-requirement-cards 任务 1.2）。

夹具纪律：迷你卡在 tmp_path 内编程构造（六件齐全，reference.tar 用 tarfile
现场打包，不新增 data/l2b 交付清单文件、不依赖 data/ 实库内容），三种结局：
  1. 通过——有效迷你卡 exit 0，报告 hidden/nfr 全绿、覆盖无缺口；
  2. 失败——隐藏测试在参考实现上不过 → exit 3（判定不过）；
  3. 缺覆盖——`# covers:` 注解缺 REQ-2 → 默认只上报，--coverage 时 exit 3。
"""

from __future__ import annotations

import json
import tarfile

# ---------------------------------------------------------------------------
# 迷你卡夹具（编程构造，契约与真实卡一致）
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


def _hidden_source(sum_assert: str, cover_req2: bool) -> str:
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
        '    check("和", "REQ-1", t_sum)  # covers: REQ-1\n'
        + (
            '    check("零元", "REQ-2", t_zero)  # covers: REQ-2\n'
            if cover_req2
            else '    check("零元", "REQ-2", t_zero)\n'
        )
        + "    for name, ok in CASES:\n"
        '        print(("PASS" if ok else "FAIL"), name)\n'
        '    passed = sum(1 for _, ok in CASES if ok)\n'
        '    print("SUMMARY passed=%d failed=%d" % (passed, len(CASES) - passed))\n'
        "    return 1 if any(not ok for _, ok in CASES) else 0\n"
        'if __name__ == "__main__":\n'
        "    sys.exit(main())\n"
    )


def _make_card(cards_root, card_id, hidden_source):
    """编程构造六件迷你卡（reference.tar 现场打包，不污染 data/ 实库）。"""
    card_dir = cards_root / card_id
    card_dir.mkdir(parents=True)
    impl = card_dir / "_staging_impl.py"
    impl.write_text(IMPL_SOURCE, encoding="utf-8")
    with tarfile.open(str(card_dir / "reference.tar"), "w") as tf:
        tf.add(str(impl), arcname="mini_calc.py")
    impl.unlink()
    (card_dir / "hidden_tests.py").write_text(hidden_source, encoding="utf-8")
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


# ---------------------------------------------------------------------------
# 三结局契约
# ---------------------------------------------------------------------------


def test_validate_pass(run_cli, iso_dir):
    """结局 1 通过：有效迷你卡 exit 0，报告全绿字段齐备，--coverage 仍过。"""
    cards = _make_card(iso_dir / "cards", "mini-ok", _hidden_source("3", cover_req2=True))
    out = iso_dir / "report.json"
    p = run_cli("l2b_validate.py", "--cards", str(cards.parent), "--coverage", "--json-out", str(out))
    assert p.returncode == 0, p.stderr
    report = json.loads(out.read_text(encoding="utf-8"))
    assert report["summary"]["cards"] == 1 and report["summary"]["invalid"] == 0
    card = report["cards"][0]
    assert card["card"] == "mini-ok" and card["valid"] is True
    assert card["hidden_all_pass"] is True and card["hidden_total"] == 2
    assert card["nfr_all_pass"] is True and card["nfr_baseline"] is not None
    assert card["coverage"]["uncovered"] == []
    # 基线握手契约：参考基线经环境变量注入，字段面齐备
    assert set(card["nfr_baseline"]) >= {"smell_density_per_kloc", "security_violations", "workload_ms"}


def test_validate_hidden_fail_exit3(run_cli, iso_dir):
    """结局 2 失败：隐藏测试在参考实现上不过 → exit 3，卡标 invalid。"""
    cards = _make_card(iso_dir / "cards", "mini-bad", _hidden_source("4", cover_req2=True))
    p = run_cli("l2b_validate.py", "--cards", str(cards.parent))
    assert p.returncode == 3, p.stdout
    assert "FAIL mini-bad" in p.stderr
    assert "PASS" not in p.stdout


def test_coverage_gap_reported_then_gated(run_cli, iso_dir):
    """结局 3 缺覆盖：默认只上报 uncovered；--coverage 升级为 exit 3。"""
    cards = _make_card(iso_dir / "cards", "mini-gap", _hidden_source("3", cover_req2=False))
    out = iso_dir / "report.json"
    p = run_cli("l2b_validate.py", "--cards", str(cards.parent), "--json-out", str(out))
    assert p.returncode == 0, p.stderr
    card = json.loads(out.read_text(encoding="utf-8"))["cards"][0]
    assert card["coverage"]["uncovered"] == ["REQ-2"]
    p2 = run_cli("l2b_validate.py", "--cards", str(cards.parent), "--coverage")
    assert p2.returncode == 3
    assert "REQ 覆盖缺口" in p2.stderr


def test_emit_manifest_counts(run_cli, iso_dir):
    """--emit-manifest 按卡实况生成清单（族/档位/REQ 数/测试数字段）。"""
    cards = _make_card(iso_dir / "cards", "mini-ok", _hidden_source("3", cover_req2=True))
    out = iso_dir / "manifest.json"
    p = run_cli("l2b_validate.py", "--cards", str(cards.parent), "--emit-manifest", str(out))
    assert p.returncode == 0, p.stderr
    manifest = json.loads(out.read_text(encoding="utf-8"))
    assert manifest["card_count"] == 1
    entry = manifest["cards"][0]
    assert entry["id"] == "mini-ok" and entry["family"] == "lib" and entry["tier"] == "low"
    assert entry["req_count"] == 2 and entry["hidden_test_count"] == 2
    assert entry["seed"] is False
