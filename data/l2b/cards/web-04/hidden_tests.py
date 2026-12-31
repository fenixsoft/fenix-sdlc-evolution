#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""web-04 隐藏功能测试（L2B 卡数据件）。

用法：python3 hidden_tests.py（cwd = 被测工作区根）；退出码 0 全过 / 1 有失败。
SUMMARY 行供 l2b_validate.py 解析；每个 check(...) 行以 `# covers: REQ-x`
注解对应需求（覆盖对账依据）。
"""
from __future__ import annotations

import sys

from webapp.comments import relative_time, render_comments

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


def span_of(seq, data_id):
    """返回 (起始下标, 结束下标)（含），未找到返回 None。"""
    for i, n in enumerate(seq):
        if n[0] == "open" and n[2].get("data-id") == str(data_id):
            depth = 0
            for j in range(i + 1, len(seq)):
                m = seq[j]
                if m[0] == "open" and m[1] == "div":
                    depth += 1
                elif m[0] == "close" and m[1] == "div":
                    if depth == 0:
                        return i, j
                    depth -= 1
    return None


def inside(seq, child_id, parent_id):
    ps = span_of(seq, parent_id)
    cs = span_of(seq, child_id)
    return bool(ps and cs and ps[0] < cs[0] and cs[1] < ps[1])


NOW = 1_800_000_000


def _sample():
    return [
        {"id": 1, "author": "alice", "text": "第一楼", "ts": NOW - 10},
        {"id": 2, "author": "bob", "text": "回复第一楼", "ts": NOW - 90, "reply_to": 1},
        {"id": 3, "author": "carol", "text": "顶层", "ts": NOW - 7200},
    ]


def t_structure():
    seq = parse_html(render_comments(_sample(), now=NOW))
    divs = [n for n in seq if n[0] == "open" and n[2].get("class") == "comment"]
    assert len(divs) == 3
    assert any(n[2].get("data-id") == "1" for n in divs)
    assert "alice" in datas(seq) and "第一楼" in datas(seq)


def t_nesting_and_orphan():
    cs = _sample() + [{"id": 4, "author": "d", "text": "孤儿", "ts": NOW, "reply_to": 99}]
    seq = parse_html(render_comments(cs, now=NOW))
    assert inside(seq, 2, 1), "回复应嵌套在父评论内"
    assert not inside(seq, 4, 1), "孤儿不应嵌套"
    assert span_of(seq, 4) is not None


def t_relative_time():
    assert relative_time(NOW - 10, NOW) == "刚刚"
    assert relative_time(NOW - 90, NOW) == "1 分钟前"
    assert relative_time(NOW - 7200, NOW) == "2 小时前"
    assert relative_time(NOW - 3 * 86400, NOW) == "3 天前"
    assert relative_time(1_000_000_000, NOW) == "2001-09-09"


def t_hidden():
    cs = _sample() + [{"id": 9, "author": "e", "text": "敏感内容", "ts": NOW, "hidden": True}]
    html = render_comments(cs, now=NOW)
    assert "敏感内容" not in html
    assert "该评论已隐藏" in datas(parse_html(html))
    assert span_of(parse_html(html), 9) is not None


def t_mask():
    html = render_comments(
        [{"id": 1, "author": "a", "text": "联系 13812345678 谢谢 12345", "ts": NOW}], now=NOW)
    full = "".join(datas(parse_html(html)))
    assert "138****5678" in full
    assert "13812345678" not in full
    assert "12345" in full


def t_floors():
    seq = parse_html(render_comments(_sample(), now=NOW))
    floors = [n[2].get("data-floor") for n in seq
              if n[0] == "open" and n[2].get("class") == "comment"]
    assert floors == ["1", "2", "3"], floors


def main():
    check("结构与字段", "REQ-1", t_structure)  # covers: REQ-1
    check("嵌套与孤儿", "REQ-2", t_nesting_and_orphan)  # covers: REQ-2
    check("相对时间分档", "REQ-3", t_relative_time)  # covers: REQ-3
    check("隐藏评论", "REQ-4", t_hidden)  # covers: REQ-4
    check("手机号脱敏", "REQ-5", t_mask)  # covers: REQ-5
    check("楼层递增", "REQ-6", t_floors)  # covers: REQ-6
    passed = sum(1 for _, _, ok, _ in CASES if ok)
    failed = len(CASES) - passed
    for name, req, ok, msg in CASES:
        print(("PASS" if ok else "FAIL"), req, name, msg)
    print(f"SUMMARY passed={passed} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
