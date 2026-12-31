#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""web-03 隐藏功能测试（L2B 卡数据件）。

用法：python3 hidden_tests.py（cwd = 被测工作区根）；退出码 0 全过 / 1 有失败。
SUMMARY 行供 l2b_validate.py 解析；每个 check(...) 行以 `# covers: REQ-x`
注解对应需求（覆盖对账依据）。
"""
from __future__ import annotations

import sys

from webapp.pricetable import format_price, render_price_table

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


def t_format_price():
    assert format_price(1234) == "¥12.34"
    assert format_price(45, "USD") == "$0.45"
    assert format_price(100, "EUR") == "€1.00"
    assert format_price(990, "AUD") == "AUD9.90"
    assert format_price(-1234) == "-¥12.34"


def t_table_structure():
    items = [{"name": "鼠标", "cents": 19900}, {"name": "键盘", "cents": 34900}]
    html = render_price_table(items)
    assert 'class="price-table"' in html
    texts = datas(parse_html(html))
    assert "商品" in texts and "价格" in texts
    assert any(r[2].get("data-name") == "鼠标" for r in opens(parse_html(html), "tr"))
    assert "<x" not in render_price_table([{"name": "a<x", "cents": 1}])


def t_sort_desc():
    html = render_price_table([
        {"name": "a", "cents": 100}, {"name": "b", "cents": 500}, {"name": "c", "cents": 300}])
    names = [r[2].get("data-name") for r in opens(parse_html(html), "tr")
             if r[2].get("data-name")]
    assert names == ["b", "c", "a"], names


def t_original_price():
    html = render_price_table([{"name": "a", "cents": 800, "original_cents": 1000}])
    assert opens(parse_html(html), "s"), html
    full = "".join(datas(parse_html(html)))
    assert "¥8.00" in full and "¥10.00" in full


def t_total_row():
    html = render_price_table([{"name": "a", "cents": 100}, {"name": "b", "cents": 250}])
    total_trs = [r for r in opens(parse_html(html), "tr") if r[2].get("class") == "total"]
    assert len(total_trs) == 1
    texts = datas(parse_html(html))
    assert "合计" in texts and "¥3.50" in texts


def t_empty_and_invalid():
    assert render_price_table([]) == '<p class="empty">暂无商品</p>'
    html = render_price_table([{"cents": 5}, {"name": "x"}, {"name": "ok", "cents": 1}])
    assert len([r for r in opens(parse_html(html), "tr") if r[2].get("data-name") == "ok"]) == 1


def main():
    check("价格格式化", "REQ-1", t_format_price)  # covers: REQ-1
    check("表格结构", "REQ-2", t_table_structure)  # covers: REQ-2
    check("价格降序", "REQ-3", t_sort_desc)  # covers: REQ-3
    check("划线原价", "REQ-4", t_original_price)  # covers: REQ-4
    check("合计行", "REQ-5", t_total_row)  # covers: REQ-5
    check("空态与非法条目", "REQ-6", t_empty_and_invalid)  # covers: REQ-6
    passed = sum(1 for _, _, ok, _ in CASES if ok)
    failed = len(CASES) - passed
    for name, req, ok, msg in CASES:
        print(("PASS" if ok else "FAIL"), req, name, msg)
    print(f"SUMMARY passed={passed} failed={failed}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
