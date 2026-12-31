"""遗留 API 客户端（v1）：单次调用，不重试、不归一、错误直接上抛。

这是待迁移的遗留模块（v1 契约）：
    LegacyClient(transport).fetch(path) -> transport 的原始返回值
transport 为 callable(path)。调用方各自 try/except，行为四处不一致。
"""
from __future__ import annotations


class LegacyClient:
    def __init__(self, transport):
        self.transport = transport

    def fetch(self, path):
        return self.transport(path)
