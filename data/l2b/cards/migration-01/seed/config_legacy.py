"""遗留配置读取器（v1）：全局函数、值全为字符串、无类型无环境覆盖。

这是待迁移的遗留模块（v1 契约）：
    read_config(path) -> {key: "字符串值"}
迁移目标（v2）契约见 spec.md 固定契约段。
"""
from __future__ import annotations


def read_config(path):
    data = {}
    try:
        with open(path, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
    except OSError:
        return data
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, sep, value = line.partition("=")
        if sep:
            data[key.strip()] = value.strip()
    return data
