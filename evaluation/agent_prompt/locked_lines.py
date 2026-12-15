#!/usr/bin/env python3
"""locked_lines.py — 列出候选模板中含测试锁定短语（assert_in_static）的行号，去重时保护这些行。"""
import json, sys
from pathlib import Path
agent, path = sys.argv[1], Path(sys.argv[2])
c = json.load(open(Path(__file__).resolve().parent / "contracts" / f"{agent}.json"))
lines = path.read_text(encoding="utf-8").splitlines()
for i, line in enumerate(lines, 1):
    hits = [v for v in c["test_locked"]["assert_in_static"] if v in line]
    if hits:
        print(f"{i:4d}: {' | '.join(h[:28] for h in hits[:4])}{' …' if len(hits) > 4 else ''}")
