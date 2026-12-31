# ADR-018：evaluation LLM 调用统一经 provider 注入缝可离线桩化

date: 2026-12-31
status: accepted

## Context

AX 量表审计首次在 evaluation/ 引入 LLM 调用（rubric 引导的 judge），此前 evaluation/*.py 全部是确定性工具、无 LLM 调用先例；tests/ 准入禁触真实路径与网络（ADR-003 的黑盒契约纪律），judge 若内嵌具体模型 SDK，契约测试将依赖网络与在线计费模型，无法确定性复跑，回归防线失效。

## Decision

evaluation 内 LLM 调用一律经 provider 注入缝，工具自身不内嵌 SDK：`--judge-stub` 提供离线桩（响应按序消费或单响应重复使用，耗尽显式报错），`--provider-cmd` 提供生产缝（子进程：prompt 走 stdin、响应文本走 stdout，超时与非 0 退出码显式裁决）。tests 与 `--validate` 自检一律用桩转录 + 桩响应，不触网络。

## Consequences

契约测试与离线自检确定性全绿、不依赖网络与计费；更换 judge 模型只动 provider 适配层（`evaluation/ax/provider_bigmodel.py` 即一例），工具主体不动。代价：生产 provider 需逐一适配命令行形态；桩响应与实际调用次数错配靠「耗尽报错」暴露，防静默错配。
