"""遗留应用日志（v1）：全局函数直接 print，无级别无格式无注入。

这是待集成的遗留模块（v1 契约）：
    log("消息")  # 直接 print 到 stdout
缺陷：级别全靠文本前缀人肉看；无法重定向（测试里没法捕获）。
"""
from __future__ import annotations


def log(message):
    print(message)
