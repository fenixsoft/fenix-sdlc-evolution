"""遗留数据同步（v1）：一次性全量覆盖写，无断点无死信无指标。

这是待集成的遗留模块（v1 契约）：
    sync_all(records, sink)  # 中途失败从头再来
缺陷：坏记录直接抛异常中止整批；重复跑会重复写入；失败无处可查。
"""
from __future__ import annotations


def sync_all(records, sink):
    for record in records:
        sink([record])
