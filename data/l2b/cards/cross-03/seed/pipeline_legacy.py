"""遗留命令处理（v1）：三个散装函数，无审计无脱敏。

这是待集成的遗留模块（v1 契约）：
    parse_command(raw) -> dict | None
    validate_command(cmd, rules) -> bool
    execute_command(cmd) -> 任意
缺陷：调用方自行串联，错误分支无留痕；payload 里的密码原样进日志。
"""
from __future__ import annotations


def parse_command(raw):
    if not isinstance(raw, dict):
        return None
    if "action" not in raw or "payload" not in raw:
        return None
    return raw


def validate_command(cmd, rules):
    check = rules.get(cmd.get("action"))
    return check is None or check(cmd.get("payload", {}))


def execute_command(cmd):
    handlers = {"noop": lambda p: "done"}
    handler = handlers.get(cmd.get("action"))
    return handler(cmd.get("payload", {})) if handler else None
