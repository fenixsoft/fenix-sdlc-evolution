#!/usr/bin/env python3
"""provenance_strip.py — agents_v2a 第一步：把括号内的 SPEC 名出处标签移出模板，写入 PROVENANCE.md。

只处理「括号组内的 kebab-case SPEC 标签」（add-/fix-/evo-/improve-… 开头，至少两段）：
  （强制，<tag>）→（强制）  ·  （<tag>，强制，≤10 行）→（强制，≤10 行）  ·  （<tag>）→ 整组删除
  （<tag>，违反 = X）→（违反 = X）  ·  （<tag> 3.3）→ 整组删除  ·  （分片直写，<tag>）→（分片直写）
不处理：事故叙述/日期/评审哈希（含解释性内容，属 v2b 范围）；反引号内的路径/参数（如 `--add-project`）。
用法：python3 evaluation/agent_prompt/provenance_strip.py --agents-dir <候选目录> --out <PROVENANCE.md>
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

TAG = r"(?<![-`\w/])((?:add|fix|evo|improve|decouple|refactor|integrate|remove)-[a-z0-9]+(?:-[a-z0-9]+)+)"
TAG_RE = re.compile(TAG)
# 括号组（不含嵌套括号），组内含至少一个标签
GROUP_RE = re.compile(r"（[^（）]*）|\([^()]*\)")
SEP_RE = re.compile(r"^[，,、/\s]+|[，,、/\s]+$")
DOUBLE_SEP_RE = re.compile(r"[，,、]{2,}")


def strip_group(group: str, file: str, lineno: int, moved: list) -> str:
    inner = group[1:-1]
    tags = TAG_RE.findall(inner)
    if not tags:
        return group
    original = group
    # 删除标签（允许标签后跟 " 3.3" 这样的节号 / "轮 admin 实证" 这类注记保留判断：
    # 节号紧随标签则一并删；"轮 admin 实证"/"停车事故实证" 为纯出处 → 整组删）
    new = TAG_RE.sub("", inner)
    new = re.sub(r"\s+\d+\.\d+\b", "", new)              # 节号
    new = SEP_RE.sub("", new)
    new = DOUBLE_SEP_RE.sub("，", new)
    # 标签删除后残留的「，；」「，。」等悬挂分隔符
    new = re.sub(r"[，,、]\s*(?=[；;。，.])", "", new)
    new = re.sub(r"\s{2,}", " ", new)
    new = new.strip()
    pure_prov = re.fullmatch(r"(轮 admin 实证|停车事故实证|\d+\.\d+|事故实证)", new) or new == ""
    if pure_prov:
        moved.append((file, lineno, tags, original, ""))
        return ""
    # 前导分隔符残留（如 "，违反 = X"）已在 SEP_RE 处理
    moved.append((file, lineno, tags, original, f"（{new}）"))
    return f"（{new}）"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--agents-dir", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args(argv)
    d = Path(args.agents_dir)
    moved: list = []
    for p in sorted(d.glob("*.md")):
        if p.name == "PROVENANCE.md":
            continue
        lines = p.read_text(encoding="utf-8").splitlines(keepends=True)
        out = []
        for i, line in enumerate(lines, 1):
            # 跳过反引号围住的片段：按反引号切片，只处理非代码片段
            parts = re.split(r"(`[^`]*`)", line)
            for k, part in enumerate(parts):
                if part.startswith("`"):
                    continue
                parts[k] = GROUP_RE.sub(lambda m: strip_group(m.group(0), p.name, i, moved), part)
            out.append("".join(parts))
        p.write_text("".join(out), encoding="utf-8")
    lines = ["# PROVENANCE — agents/*.md 出处便签（agents_v2a 移出）", "",
             "> 本文件不进任何 agent 的提示词。记录 v2a 从模板括号组里移出的 SPEC 名标签，供人类溯源。",
             "> 规则：括号组内 kebab-case SPEC 标签被移出；组内其余文字（强制 / 违反 = … / 节选说明）原位保留；",
             "> 整组只剩标签/节号/「…实证」注记的，整组删除。事故叙述、日期、评审哈希未处理（v2b 范围）。", "",
             "| 文件 | 行 | 标签 | 原括号组 | 替换为 |", "|---|---|---|---|---|"]
    for f, ln, tags, orig, rep in moved:
        esc = lambda s: s.replace("|", "\\|")
        lines.append(f"| {f} | {ln} | {' '.join(tags)} | {esc(orig)} | {esc(rep) or '（删除）'} |")
    Path(args.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"moved {len(moved)} tag groups across {len({m[0] for m in moved})} files → {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
