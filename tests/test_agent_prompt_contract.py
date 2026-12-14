"""agent_prompt 契约清单 + linter 黑盒契约用例（tmp 迷你 fenixd 仓，零外部依赖）。

锁定契约：
- contract_inventory.py：抽取占位符 / load-bearing 字面量（core 引用）/ JSON 键 /
  静态短语锁（tests assertIn 且在模板内）；动态段短语锁单列不入静态集；
- lint_agent_contracts.py：v1 自洽 PASS；改掉 load-bearing 字面量或 JSON 键 → FAIL；
  占位符改名 → FAIL；--compare 对 REQUIRED 集合漂移敏感。
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TOOL_DIR = PROJECT_ROOT / "evaluation" / "agent_prompt"

TEMPLATE = """你是 X Agent。读取 {report_path} 并写 {result_path}。

- MUST 提供 `assertion_triage` 与 `classification`，写回 `.fenix-run-result.json`。
- 效率纪律：最终回复 ≤10 行。

```json
{"status": "verified", "bugs": [], "assertion_triage": [{"assertion": "a"}]}
```
"""


def _run(tool: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(TOOL_DIR / tool), *args],
                          capture_output=True, text=True, timeout=60, cwd=str(PROJECT_ROOT))


def _make_repo(tmp: Path) -> Path:
    root = tmp / "fenixd"
    (root / "agents").mkdir(parents=True)
    (root / "core" / "agent_runner").mkdir(parents=True)
    (root / "tests").mkdir()
    (root / "agents" / "x.md").write_text(TEMPLATE, encoding="utf-8")
    # 占位符白名单来源：prompt_builder 的 values["{...}"] 形态
    (root / "core" / "agent_runner" / "prompt_builder.py").write_text(
        'values = {"{spec_name}": s, "{report_path}": p, "{result_path}": r}\n', encoding="utf-8")
    # load-bearing 字面量：core 引用
    (root / "core" / "v.py").write_text('KEY = "assertion_triage"\n', encoding="utf-8")
    # 静态短语锁 + 动态段锁
    (root / "tests" / "test_x.py").write_text(
        'from core.agent_runner.prompt_builder import AGENT_PROMPT_DIR\n'
        't = (AGENT_PROMPT_DIR / "x.md").read_text()\n'
        'def test_a():\n    assert "效率纪律" in t\n    assert "最终回复 ≤10 行" in t\n'
        '    assert "## 项目附加提示词" in t + "## 项目附加提示词"\n', encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=str(root), check=True)
    subprocess.run(["git", "add", "-A"], cwd=str(root), check=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "i"],
                   cwd=str(root), check=True)
    return root


def test_inventory_and_linter_roundtrip(tmp_path):
    root = _make_repo(tmp_path)
    contracts = tmp_path / "contracts"
    p = _run("contract_inventory.py", "--fenixd-root", str(root), "--out", str(contracts))
    assert p.returncode == 0, p.stderr
    inv = json.loads((contracts / "x.json").read_text(encoding="utf-8"))
    assert set(inv["placeholders"]) == {"{report_path}", "{result_path}"}
    assert inv["placeholders_orphan"] == []
    lit = {l["literal"]: l for l in inv["literals"]}
    assert lit["assertion_triage"]["load_bearing"] is True
    assert "status" in inv["json_keys"] and "assertion_triage" in inv["json_keys"]
    assert "效率纪律" in inv["test_locked"]["assert_in_static"]
    assert "## 项目附加提示词" in inv["test_locked"]["assert_in_dynamic_only"]

    # v1 自洽 PASS
    p = _run("lint_agent_contracts.py", "--agents-dir", str(root / "agents"), "--contracts", str(contracts))
    assert p.returncode == 0, p.stdout + p.stderr
    assert "RESULT: PASS" in p.stdout and "advisory_missing=0" in p.stdout

    # 变体 1：改掉 load-bearing 字面量 → FAIL（literals + json_keys 双报）
    v = tmp_path / "v"
    v.mkdir()
    (v / "x.md").write_text(TEMPLATE.replace("assertion_triage", "attri_bution"), encoding="utf-8")
    p = _run("lint_agent_contracts.py", "--agents-dir", str(v), "--contracts", str(contracts))
    assert p.returncode == 1 and "RESULT: FAIL" in p.stdout
    assert "assertion_triage" in p.stdout

    # 变体 2：占位符改名 → FAIL
    (v / "x.md").write_text(TEMPLATE.replace("{report_path}", "{report}"), encoding="utf-8")
    p = _run("lint_agent_contracts.py", "--agents-dir", str(v), "--contracts", str(contracts))
    assert p.returncode == 1 and "{report_path}" in p.stdout

    # 变体 3：只删策略句（非契约）→ PASS 但 advisory 报告短语锁缺失
    (v / "x.md").write_text(TEMPLATE.replace("- 效率纪律：最终回复 ≤10 行。", ""), encoding="utf-8")
    p = _run("lint_agent_contracts.py", "--agents-dir", str(v), "--contracts", str(contracts))
    assert p.returncode == 0 and "advisory_missing=2" in p.stdout

    # 双语漂移：英文版丢了 JSON 键 → --compare FAIL
    en = tmp_path / "en"
    en.mkdir()
    (en / "x.md").write_text("You are X. Read {report_path}, write {result_path}. `assertion_triage`.", encoding="utf-8")
    p = _run("lint_agent_contracts.py", "--compare", str(root / "agents"), str(en), "--contracts", str(contracts))
    assert p.returncode == 1 and "DRIFT x" in p.stdout
