#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""robot_maintainer ``--eval-cmd`` 注入缝的契约测试桩（非 pytest 用例，conftest
collect_ignore_glob 排除收集）。

用法: python3 tests/fixtures/robot_eval_stub.py <out_path> <mode>

mode:
  improve — 候选 60% 配对格更好（序贯门预算内 commit）
  none    — 零效应（预算耗尽 no-commit → hold）
  guard   — 改善但护栏 pseudo_fix_rate 越线（一票否决 → reject）

输出 JSON 与内置 dev 批次评测同形态：adjudication（raw 未符号化差）/
ni_dims / guardrails / batch。夹具纪律：全部合成序列，不触真实评测资源。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

IMPROVE = [0.5 if i % 5 < 3 else -0.3 for i in range(50)]
NONE = [0.0] * 30
FLAT = [0.0] * 50

MODES = {
    "improve": {"adjudication": {"metric": "first_pass_rate", "diffs": IMPROVE},
                "ni_dims": {"retention": {"diffs": FLAT}, "rounds": {"diffs": FLAT}},
                "guardrails": {"pseudo_fix_rate": 0.0, "misfix_rate": None}},
    "none": {"adjudication": {"metric": "first_pass_rate", "diffs": NONE},
             "ni_dims": {"retention": {"diffs": FLAT}, "rounds": {"diffs": FLAT}},
             "guardrails": {"pseudo_fix_rate": 0.0, "misfix_rate": None}},
    "guard": {"adjudication": {"metric": "first_pass_rate", "diffs": IMPROVE},
              "ni_dims": {"retention": {"diffs": FLAT}, "rounds": {"diffs": FLAT}},
              "guardrails": {"pseudo_fix_rate": 0.2, "misfix_rate": None}},
}


def main() -> int:
    if len(sys.argv) < 3:
        print("用法: robot_eval_stub.py <out_path> <mode>", file=sys.stderr)
        return 2
    out_path, mode = Path(sys.argv[1]), sys.argv[2]
    if mode not in MODES:
        print(f"未知 mode: {mode}", file=sys.stderr)
        return 2
    data = dict(MODES[mode])
    data["batch"] = f"stub-{mode}"
    out_path.write_text(json.dumps(data, ensure_ascii=False, indent=2),
                        encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
