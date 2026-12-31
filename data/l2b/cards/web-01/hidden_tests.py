#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""web-01 隐藏功能测试（L2B 卡数据件）。

用法：python3 hidden_tests.py（cwd = 被测工作区根）；退出码 0 全过 / 1 有失败。
SUMMARY 行供 l2b_validate.py 解析；每个 check(...) 行以 `# covers: REQ-x`
注解对应需求（覆盖对账依据）。
"""
from __future__ import annotations

import sys

from webapp.render import render_tag_cloud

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


def t_renders_anchors():
    html = render_tag_cloud([{"tag": "python", "count": 3}, {"tag": "git", "count": 5}])
    anchors = opens(parse_html(html), "a")
    assert len(anchors) == 2, anchors
    assert all(a[2].get("class") == "tag" for a in anchors)
    assert anchors[0][2].get("data-count") == "5"
    assert anchors[1][2].get("data-count") == "3"


def t_escape():
    html = render_tag_cloud([{"tag": "a&b<c>", "count": 1}])
    assert "&amp;" in html and "&lt;" in html, html
    assert opens(parse_html(html), "script") == []


def t_order():
    html = render_tag_cloud([
        {"tag": "b", "count": 2}, {"tag": "a", "count": 9}, {"tag": "c", "count": 2}])
    assert datas(parse_html(html)) == ["a", "b", "c"]


def t_empty_and_invalid():
    assert 'class="tag-cloud"' in render_tag_cloud([])
    assert 'class="tag-cloud"' in render_tag_cloud(None)
    html = render_tag_cloud(["bad", 3, {"tag": "ok", "count": 1}, {"tag": 7, "count": 1}])
    assert len(opens(parse_html(html), "a")) == 1


def main():
    check("渲染锚点与计数", "REQ-1", t_renders_anchors)  # covers: REQ-1
    check("特殊字符转义", "REQ-1", t_escape)  # covers: REQ-1
    check("计数降序同名典序", "REQ-2", t_order)  # covers: REQ-2
    check("空输入与非法项", "REQ-3", t_empty_and_invalid)  # covers: REQ-3
    passed = sum(1 for _, _, ok, _ in CASES if ok)
    failed = len(CASES) - passed
    for name, req, ok, msg in CASES:
        print(("PASS" if ok else "FAIL"), req, name, msg)
    print(f"SUMMARY passed={passed} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
