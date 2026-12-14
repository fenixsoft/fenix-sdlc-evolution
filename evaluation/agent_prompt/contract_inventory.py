#!/usr/bin/env python3
"""contract_inventory.py — agent 提示词契约清单（agent prompt 实验的前置，零 LLM 成本）。

动机：agents/*.md 里三类内容交织——机器契约（schema/枚举/路径/标记串，代码按它校验）、
行为策略（可重写、需测量）、出处/理由（SPEC 标签/事故叙述）。重写前必须把「承重墙」
显式化，否则 96 个测试文件里约 767 条短语锁断言与 core/ 的硬校验会在事后才告诉你哪句
不能动。本脚本对每个 agents/<x>.md 抽取：

- placeholders：``{snake_case}`` 占位符；对照 prompt_builder 的填充白名单，列出
  「模板引用但代码不填」的孤儿占位符；
- literals：反引号代码_span_ 中机器形态的字面量（含 . _ - / 或纯 ASCII 标识符），
  并 grep core/ bin/ tests/ 统计引用数（code_refs>0 = 承重）；JSON 代码块的键；
- test_locked_phrases：tests/*.py 中读取该模板后 assertIn/assertNotIn 的字面量
  （启发式：测试文件引用 agents/<x>.md 或 AGENT_PROMPT_DIR 且断言变量来自 read_text）；
- code_refs：core/ bin/ 中引用 agents/<x>.md 的文件清单（耦合地图）。

产出：evaluation/agent_prompt/contracts/<agent>.json + _index.json。
用法：python3 evaluation/agent_prompt/contract_inventory.py --fenixd-root /mnt/docker-nvme/root/fenixd-eval-pinned
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path

EVAL_ROOT = Path(__file__).resolve().parent.parent
OUT_DEFAULT = EVAL_ROOT / "agent_prompt" / "contracts"
FENIXD_DEFAULT = Path("/mnt/docker-nvme/root/fenixd-eval-pinned")

PLACEHOLDER_RE = re.compile(r"\{[a-z_][a-z0-9_]*\}")
CODESPAN_RE = re.compile(r"`([^`\n]+)`")
JSON_BLOCK_RE = re.compile(r"```json\s*\n(.*?)```", re.DOTALL)
JSON_KEY_RE = re.compile(r'"([A-Za-z_][A-Za-z0-9_]*)"\s*:')
SEPARATOR_RE = re.compile(r"[._/:=\[\]<>]")
KEBAB_RE = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)+")
ASSERT_IN_RE = re.compile(r"assert(?:Not)?In\(\s*(?:f?\"((?:[^\"\\]|\\.)*)\"|f?'((?:[^'\\]|\\.)*)')\s*,")
TEMPLATE_READ_RE = re.compile(
    r"(?:AGENT_PROMPT_DIR\s*/\s*\"([a-z-]+\.md)\"|agents[\"'/ ,]+\"?([a-z-]+\.md)\"?|\"agents\",\s*\"([a-z-]+\.md)\")")


def _existing(root: Path, paths: list) -> list:
    """pathspec 只保留工作树内在场的路径（不存在的 pathspec 让 git grep 整体 fatal）。"""
    return [x for x in paths if (root / x).exists()]


def git_grep_count(pattern: str, root: Path, paths: list) -> int:
    paths = _existing(root, paths)
    if not paths:
        return 0
    try:
        p = subprocess.run(
            ["git", "grep", "-c", "-F", "--", pattern, *paths],
            cwd=str(root), capture_output=True, text=True)
        if p.returncode not in (0, 1):
            return 0
        return sum(int(l.rsplit(":", 1)[1]) for l in p.stdout.splitlines() if ":" in l)
    except (OSError, ValueError):
        return 0


def git_grep_files(pattern: str, root: Path, paths: list) -> list:
    paths = _existing(root, paths)
    if not paths:
        return []
    try:
        p = subprocess.run(["git", "grep", "-l", "-F", "--", pattern, *paths],
                           cwd=str(root), capture_output=True, text=True)
        return p.stdout.split() if p.returncode == 0 else []
    except OSError:
        return []


def prompt_builder_placeholder_whitelist(root: Path) -> set:
    src = (root / "core" / "agent_runner" / "prompt_builder.py").read_text(encoding="utf-8")
    return set(re.findall(r'values\["(\{[a-z_][a-z0-9_]*\})"\]', src)) | set(
        re.findall(r'"(\{[a-z_][a-z0-9_]*\})":', src))


def test_locked_phrases(root: Path, agent_file: str) -> dict:
    """tests/*.py 中引用该模板的文件里，assertIn/assertNotIn 的字面量（启发式）。"""
    files = git_grep_files(agent_file, root, ["tests"]) or []
    must, must_not = set(), set()
    for f in files:
        text = (root / f).read_text(encoding="utf-8", errors="ignore")
        if "assert" not in text:
            continue
        # 只取读模板的文件（防 tests 内其它无关断言混入）
        if not (TEMPLATE_READ_RE.search(text) or "AGENT_PROMPT_DIR" in text
                or "agent_prompt_path(" in text or "_load_agent_template(" in text
                or "agents/" in text):
            continue
        for m in re.finditer(r"assert(In|NotIn)\(\s*(f?\"(?:[^\"\\]|\\.)*\"|f?'(?:[^'\\]|\\.)*')\s*,", text):
            lit = (m.group(2)[1:] if m.group(2)[0] in "fF" else m.group(2))[1:-1]
            if not lit.strip() or "\\n" in lit:
                continue
            (must if m.group(1) == "In" else must_not).add(lit)
        # pytest 原生形态：assert "<lit>" (not) in <var>
        for m in re.finditer(r"assert\s+(f?\"(?:[^\"\\]|\\.)*\"|f?'(?:[^'\\]|\\.)*')\s+(not\s+)?in\s+\w+", text):
            raw = m.group(1)
            lit = (raw[1:] if raw[0] in "fF" else raw)[1:-1]
            if not lit.strip() or "\\n" in lit:
                continue
            (must_not if m.group(2) else must).add(lit)
    return {"files": files, "assert_in": sorted(must), "assert_not_in": sorted(must_not)}


def inventory_agent(root: Path, agent_path: Path, whitelist: set) -> dict:
    text = agent_path.read_text(encoding="utf-8")
    name = agent_path.name
    placeholders = sorted(set(PLACEHOLDER_RE.findall(text)))
    spans = sorted({m.group(1).strip() for m in CODESPAN_RE.finditer(text)})
    literals = []
    for sp in spans:
        if not sp or len(sp) > 80:
            continue
        if " " in sp:
            # 带空格：只保留命令行/路径形态（含 / 或以 - 开头的参数），自然语言短语跳过
            if "/" not in sp and not sp.startswith("-"):
                continue
        elif not (SEPARATOR_RE.search(sp) or KEBAB_RE.fullmatch(sp)):
            # 无空格：须含分隔符（. _ - / : 等机器形态）或为 kebab-case 状态词
            continue
        code_refs = git_grep_count(sp, root, ["core", "bin"])
        test_refs = git_grep_count(sp, root, ["tests"])
        literals.append({"literal": sp, "code_refs": code_refs, "test_refs": test_refs,
                         "load_bearing": code_refs > 0 or test_refs > 0})
    json_keys = set()
    for block in JSON_BLOCK_RE.findall(text):
        try:
            obj = json.loads(block)
            json_keys |= _keys_of(obj)
        except json.JSONDecodeError:
            json_keys |= set(JSON_KEY_RE.findall(block))
    locked = test_locked_phrases(root, name)
    # 静态短语锁 = 断言字面量中当前确实出现在静态模板里的（其余锁定的是 prompt_builder
    # 动态注入段，对静态模板重写不敏感，单列 dynamic 锁供参考）
    locked = dict(locked)
    locked["assert_in_static"] = [v for v in locked["assert_in"] if v in text]
    locked["assert_in_dynamic_only"] = [v for v in locked["assert_in"] if v not in text]
    code_refs = git_grep_files(name, root, ["core", "bin"])
    lines = text.splitlines()
    return {
        "agent": name,
        "lines": len(lines),
        "chars": len(text),
        "placeholders": placeholders,
        "placeholders_orphan": [p for p in placeholders if p not in whitelist],
        "literals": literals,
        "literals_load_bearing_n": sum(1 for l in literals if l["load_bearing"]),
        "json_keys": sorted(json_keys),
        "test_locked": locked,
        "code_refs": code_refs,
        "spec_tags": sorted(set(re.findall(
            r"[（(](?:强制[，,]\s*)?((?:add|fix|evo|improve|decouple|refactor|integrate|remove)-[a-z0-9-]+)", text))),
        # 出处/理由行：带 SPEC 标签（全角/半角括号）或评审条目哈希的行——v2a 阶段候选移出项
        "provenance_lines": sum(1 for l in lines if re.search(
            r"[（(](?:强制[，,]\s*)?(add|fix|evo|improve|decouple|refactor|integrate|remove)-[a-z0-9-]+|评审 [0-9a-f]{12}|code-review item|evo-[a-z-]+\b", l)),
    }


def _keys_of(obj) -> set:
    keys = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            keys.add(k)
            keys |= _keys_of(v)
    elif isinstance(obj, list):
        for v in obj:
            keys |= _keys_of(v)
    return keys


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="agent 提示词契约清单抽取")
    ap.add_argument("--fenixd-root", default=str(FENIXD_DEFAULT))
    ap.add_argument("--out", default=str(OUT_DEFAULT))
    ap.add_argument("--agents-dir", help="缺省 <fenixd-root>/agents")
    args = ap.parse_args(argv)
    root = Path(args.fenixd_root).resolve()
    agents_dir = Path(args.agents_dir) if args.agents_dir else root / "agents"
    whitelist = prompt_builder_placeholder_whitelist(root)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    index = []
    for p in sorted(agents_dir.glob("*.md")):
        inv = inventory_agent(root, p, whitelist)
        (out / f"{p.stem}.json").write_text(json.dumps(inv, ensure_ascii=False, indent=2), encoding="utf-8")
        index.append({k: inv[k] for k in ("agent", "lines", "chars", "literals_load_bearing_n",
                                           "placeholders_orphan", "code_refs", "spec_tags")}
                     | {"placeholders_n": len(inv["placeholders"]),
                        "literals_n": len(inv["literals"]),
                        "json_keys_n": len(inv["json_keys"]),
                        "test_locked_in_n": len(inv["test_locked"]["assert_in"]),
                        "test_locked_static_n": len(inv["test_locked"]["assert_in_static"]),
                        "test_locked_files_n": len(inv["test_locked"]["files"]),
                        "provenance_lines": inv["provenance_lines"]})
        print(f"{inv['agent']:26s} lines={inv['lines']:4d} chars={inv['chars']:6d} placeholders={len(inv['placeholders']):2d} "
              f"literals={len(inv['literals']):3d}(load-bearing {inv['literals_load_bearing_n']:3d}) "
              f"json_keys={len(inv['json_keys']):3d} test_locked(static)={len(inv['test_locked']['assert_in_static']):3d} "
              f"code_refs={len(inv['code_refs']):2d} provenance_lines={inv['provenance_lines']:3d}")
    (out / "_index.json").write_text(json.dumps({
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "fenixd_root": str(root), "agents_dir": str(agents_dir),
        "placeholder_whitelist": sorted(whitelist), "agents": index,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    tot = sum(a["lines"] for a in index)
    print(f"\n{len(index)} agents, {tot} lines → {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
