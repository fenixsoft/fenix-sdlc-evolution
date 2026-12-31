#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""web-02 隐藏功能测试（L2B 卡数据件）。

用法：python3 hidden_tests.py（cwd = 被测工作区根）；退出码 0 全过 / 1 有失败。
SUMMARY 行供 l2b_validate.py 解析；每个 check(...) 行以 `# covers: REQ-x`
注解对应需求（覆盖对账依据）。
"""
from __future__ import annotations

import sys

from webapp.crumbs import render_breadcrumbs

CASES = []


def check(name, req, fn):
    try:
        fn()
        CASES.append((name, req, True, ""))
    except Exception as e:  # 测试收集器须吞住任意断言异常再统一上报
        CASES.append((name, req, False, f"{type(e).__name__}: {e}"))


from html.parser import HTMLParser


class _SeqParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.seq = []

    def handle_starttag(self, tag, attrs):
        self.seq.append(("open", tag, dict(attrs)))

    def handle_startendtag(self, tag, attrs):
        self.seq.append(("open", tag, dict(attrs)))

    def handle_endtag(self, tag):
        self.seq.append(("close", tag, None))

    def handle_data(self, data):
        self.seq.append(("data", "#text", data))


def parse_html(html):
    p = _SeqParser()
    p.feed(html)
    p.close()
    return p.seq


def opens(seq, tag):
    return [n for n in seq if n[0] == "open" and n[1] == tag]


def datas(seq):
    return [n[2] for n in seq if n[0] == "data"]


def t_segments():
    html = render_breadcrumbs("/settings/profile")
    links = opens(parse_html(html), "a")
    assert [l[2]["href"] for l in links] == ["/", "/settings"], links
    assert "settings" in datas(parse_html(html))


def t_last_is_current():
    seq = parse_html(render_breadcrumbs("/settings/profile"))
    cur = [n for n in seq if n[0] == "open" and n[2].get("class") == "current"]
    assert len(cur) == 1 and cur[0][1] == "span", cur
    assert cur[0][2].get("data-path") == "/settings/profile"
    assert "profile" in datas(seq)


def t_root_and_escape():
    seq = parse_html(render_breadcrumbs("/"))
    assert opens(seq, "a") == []
    assert "首页" in datas(seq)
    assert len([n for n in seq if n[0] == "open" and n[2].get("class") == "current"]) == 1
    seq2 = parse_html(render_breadcrumbs("/a//b"))
    assert [l[2]["href"] for l in opens(seq2, "a")] == ["/", "/a"]
    assert "&lt;" in render_breadcrumbs("/x<y")


def main():
    check("路径分段累积", "REQ-1", t_segments)  # covers: REQ-1
    check("末级当前态", "REQ-2", t_last_is_current)  # covers: REQ-2
    check("根路径与空段转义", "REQ-3", t_root_and_escape)  # covers: REQ-3
    passed = sum(1 for _, _, ok, _ in CASES if ok)
    failed = len(CASES) - passed
    for name, req, ok, msg in CASES:
        print(("PASS" if ok else "FAIL"), req, name, msg)
    print(f"SUMMARY passed={passed} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
