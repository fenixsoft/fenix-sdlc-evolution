#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""web-05 隐藏功能测试（L2B 卡数据件）。

用法：python3 hidden_tests.py（cwd = 被测工作区根）；退出码 0 全过 / 1 有失败。
SUMMARY 行供 l2b_validate.py 解析；每个 check(...) 行以 `# covers: REQ-x`
注解对应需求（覆盖对账依据）。
"""
from __future__ import annotations

import sys

from webapp.dashboard import render_dashboard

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


def _payload():
    return {
        "title": "运营面板",
        "stats": [{"label": "订单", "value": 128}, {"label": "退款", "value": 3}],
        "rows": [{"name": "华东", "score": 88}, {"name": "华北", "score": 95}],
        "progress": {"label": "目标达成", "done": 34, "total": 40},
        "alerts": ["库存告警"],
        "page": {"current": 2, "pages": 5},
    }


def t_title():
    html = render_dashboard(_payload())
    assert "<h1>运营面板</h1>" in html


def t_stat_cards():
    seq = parse_html(render_dashboard(_payload()))
    stats = [n for n in seq if n[0] == "open" and n[2].get("class") == "stat"]
    assert len(stats) == 2
    assert len([n for n in seq if n[0] == "open"
                and n[2].get("class") == "stat-label"]) == 2
    assert len([n for n in seq if n[0] == "open"
                and n[2].get("class") == "stat-value"]) == 2
    assert "128" in datas(seq)


def t_rows_sorted_and_escaped():
    html = render_dashboard({"rows": [{"name": "a<b", "score": 1}, {"name": "华东", "score": 9}]})
    assert "&lt;b" in html
    assert "a<b" not in html
    tds = datas(parse_html(html))
    assert tds.index("华东") < tds.index("a<b")


def t_progress():
    html = render_dashboard({"progress": {"done": 34, "total": 40}})
    assert 'data-percent="85"' in html
    assert 'data-percent="0"' in render_dashboard({"progress": {"done": 5, "total": 0}})
    assert 'data-percent="0"' in render_dashboard({"progress": {"done": 5}})


def t_alerts():
    html = render_dashboard(_payload())
    assert 'class="alerts"' in html
    assert len([n for n in parse_html(html)
                if n[0] == "open" and n[2].get("class") == "alert alert-warn"]) == 1
    assert 'class="alerts"' not in render_dashboard({"alerts": []})
    assert 'class="alerts"' not in render_dashboard({})


def t_pager():
    seq = parse_html(render_dashboard({"page": {"current": 2, "pages": 5}}))
    cls = [n[2].get("class") for n in seq if n[0] == "open"]
    assert "prev" in cls and "next" in cls
    state = [n for n in seq if n[0] == "open" and n[2].get("class") == "pager-state"]
    assert state[0][2].get("data-current") == "2" and state[0][2].get("data-pages") == "5"
    cls1 = [n[2].get("class") for n in
            parse_html(render_dashboard({"page": {"current": 1, "pages": 5}}))
            if n[0] == "open"]
    assert "prev" not in cls1 and "next" in cls1
    cls5 = [n[2].get("class") for n in
            parse_html(render_dashboard({"page": {"current": 5, "pages": 5}}))
            if n[0] == "open"]
    assert "next" not in cls5 and "prev" in cls5


def t_empty_state():
    assert '<p class="empty">暂无数据</p>' in render_dashboard({"rows": []})
    assert '<p class="empty">暂无数据</p>' in render_dashboard({})


def t_script_escaping():
    payload = _payload()
    payload["title"] = "<script>alert(1)</script>"
    payload["alerts"] = ["<script>x</script>"]
    payload["rows"] = [{"name": "<script>y</script>", "score": 1}]
    html = render_dashboard(payload)
    assert "<script>" not in html, html
    assert "&lt;script&gt;" in html


def t_theme():
    assert 'data-theme="light"' in render_dashboard(_payload())
    p = _payload()
    p["theme"] = "dark"
    assert 'data-theme="dark"' in render_dashboard(p)


def main():
    check("页头标题", "REQ-1", t_title)  # covers: REQ-1
    check("统计卡", "REQ-2", t_stat_cards)  # covers: REQ-2
    check("行表排序转义", "REQ-3", t_rows_sorted_and_escaped)  # covers: REQ-3
    check("进度条", "REQ-4", t_progress)  # covers: REQ-4
    check("告警区块", "REQ-5", t_alerts)  # covers: REQ-5
    check("分页边界", "REQ-6", t_pager)  # covers: REQ-6
    check("空态", "REQ-7", t_empty_state)  # covers: REQ-7
    check("注入转义", "REQ-8", t_script_escaping)  # covers: REQ-8
    check("主题切换", "REQ-9", t_theme)  # covers: REQ-9
    passed = sum(1 for _, _, ok, _ in CASES if ok)
    failed = len(CASES) - passed
    for name, req, ok, msg in CASES:
        print(("PASS" if ok else "FAIL"), req, name, msg)
    print(f"SUMMARY passed={passed} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
