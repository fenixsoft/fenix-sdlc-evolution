#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""bigmodel.cn 的 judge provider 适配器（SPEC add-ax-rubric-audit 任务 2.1 生产缝）。

作为 ``judge.py --provider-cmd`` 的落地实现：**stdin 收 judge 提示词，
stdout 出 judge 响应文本**（anthropic 兼容 ``/v1/messages`` 协议，text 块
拼接输出，thinking 块不进响应文本）。

凭据来源（不落盘、不打印）：

- ``--config <fenix config.yaml>``：从 ``providers[]`` 取 ``baseurl`` /
  ``apikey`` / ``model``（PyYAML 可用则结构化解析，否则报错退出——不做
  脆弱的正则抠取）；可用 ``--provider-name`` 选非缺省 provider；
- ``--api-key-env <VAR>``：改从环境变量取 key（CI 场景）。

退出码：``0`` 成功；``1`` 配置 / 网络 / 上游错误（stderr 带原因，不含密钥）。
零第三方重依赖（PyYAML 可选），可独立导入。
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.request

DEFAULT_MAX_TOKENS = 4096  # thinking 关闭时 judge JSON 本体 ≈0.5K，充裕
DEFAULT_TIMEOUT_S = 180


class ProviderError(Exception):
    pass


def load_provider(config_path, provider_name=None):
    """从 fenix config.yaml 的 providers[] 取 {baseurl, apikey, model}。"""
    try:
        import yaml
    except ImportError:
        raise ProviderError(
            "解析 config.yaml 需要 PyYAML（pip3 install pyyaml）；"
            "或改用 --api-key-env 传环境变量 + --base-url/--model 显式给出")
    try:
        data = yaml.safe_load(open(config_path, encoding="utf-8"))
    except OSError as e:
        raise ProviderError(f"config 不可读: {config_path} ({e})")
    except Exception as e:  # yaml.YAMLError 等一律按配置错误处理
        raise ProviderError(f"config 解析失败: {config_path} ({e})")
    providers = ((data or {}).get("llm") or {}).get("providers") \
        or (data or {}).get("providers") or []  # fenixd 现形 llm.providers[]
    if not isinstance(providers, list) or not providers:
        raise ProviderError(f"config 无 providers[]: {config_path}")
    for p in providers:
        if isinstance(p, dict) and (provider_name is None
                                    or p.get("name") == provider_name):
            for k in ("baseurl", "apikey", "model"):
                if not p.get(k):
                    raise ProviderError(
                        f"provider {p.get('name')!r} 缺 {k}（config: "
                        f"{config_path}）")
            return {"baseurl": str(p["baseurl"]), "apikey": str(p["apikey"]),
                    "model": str(p["model"])}
    raise ProviderError(f"config 无名为 {provider_name!r} 的 provider")


def complete(baseurl, apikey, model, prompt, max_tokens=DEFAULT_MAX_TOKENS,
             timeout_s=DEFAULT_TIMEOUT_S, thinking="disabled") -> str:
    """一次 /v1/messages 调用；返回 text 块拼接（thinking 不进输出）。

    ``thinking="disabled"``（默认）显式关闭思考链：judge 要的是结构化
    JSON，长上下文上放任思考会烧穿 max_tokens 且不产出 text 块；需要
    思考深的批次显式传 ``--thinking enabled``。
    """
    url = baseurl.rstrip("/") + "/v1/messages"
    body = {
        "model": model, "max_tokens": max_tokens,
        "messages": [{"role": "user", "content": prompt}],
    }
    if thinking in ("enabled", "disabled"):
        body["thinking"] = {"type": thinking}
    req = urllib.request.Request(url, data=json.dumps(body).encode("utf-8"),
                                 method="POST", headers={
        "content-type": "application/json",
        "x-api-key": apikey,
        "authorization": f"Bearer {apikey}",
        "anthropic-version": "2023-06-01",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout_s) as resp:
            out = json.loads(resp.read())
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:300]
        raise ProviderError(f"上游 HTTP {e.code}: {detail}")
    except (urllib.error.URLError, OSError, TimeoutError) as e:
        raise ProviderError(f"上游不可达: {e}")
    blocks = out.get("content") or []
    text = "".join(str(b.get("text") or "") for b in blocks
                   if isinstance(b, dict) and b.get("type") == "text")
    if not text.strip():
        raise ProviderError(
            f"上游响应无 text 块（stop_reason={out.get('stop_reason')!r}）")
    return text


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="bigmodel.cn judge provider（stdin=prompt, stdout=响应文本）")
    ap.add_argument("--config", help="fenix config.yaml（providers[] 取凭据）")
    ap.add_argument("--provider-name", help="选非缺省 provider（默认首个）")
    ap.add_argument("--api-key-env", help="改从该环境变量取 API key")
    ap.add_argument("--base-url", help="显式端点（免 config）")
    ap.add_argument("--model", help="显式模型（免 config）")
    ap.add_argument("--max-tokens", type=int, default=DEFAULT_MAX_TOKENS)
    ap.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT_S)
    ap.add_argument("--thinking", choices=("enabled", "disabled"),
                    default="disabled",
                    help="思考链开关（默认 disabled：judge 要结构化 JSON，"
                         "长上下文放任思考会烧穿 max_tokens 无 text 块）")
    args = ap.parse_args(argv)

    prompt = sys.stdin.read()
    try:
        apikey = model = baseurl = None
        if args.config:
            prov = load_provider(args.config, args.provider_name)
            baseurl, apikey, model = (prov["baseurl"], prov["apikey"],
                                      prov["model"])
        elif not (args.base_url and args.model and args.api_key_env):
            raise ProviderError(
                "凭据来源缺一：--config <config.yaml> 或 "
                "--base-url + --model + --api-key-env 三件显式给出")
        if args.base_url:
            baseurl = args.base_url
        if args.model:
            model = args.model
        if args.api_key_env:
            import os
            apikey = os.environ.get(args.api_key_env, "")
        if not apikey:
            raise ProviderError(f"环境变量 {args.api_key_env} 为空")
        text = complete(baseurl, apikey, model, prompt, args.max_tokens,
                        args.timeout, args.thinking)
        sys.stdout.write(text)
        return 0
    except ProviderError as e:
        print(f"provider_bigmodel 错误: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
