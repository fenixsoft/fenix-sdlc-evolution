# ADR-005：扰动注入通道选型——API 走本地 HTTP 代理、工具走 PATH 影子 shim，不改患者源码

date: 2026-12-31
status: accepted

## Context

L3 扰动注入要度量 fenix 的伪失败防线与自愈链路，扰动面覆盖 LLM API、工具调用、环境、仓库四层。API 层扰动（限流、漏响应等）若靠修改 fenix 或评测器源码实现，每类扰动都要一份补丁、随 fenix 升级即碎，且注入逻辑渗入被测对象破坏患者纯净性；工具与环境层同样需要一条与被测代码解耦的统一通道。通道一旦各自为政，触发校验（扰动是否真的落地）也无法统一口径。

## Decision

- API 层扰动一律经本地 HTTP 代理（`evaluation/faults/llm_proxy.py`）注入：代理位于患者与上游 LLM API 之间，改写请求/响应，不改任何源码。
- 工具层经 PATH 影子 shim 注入（shim 台账记录 faulted_invocations 作为触发证据）；环境层在沙箱 spawn 环境注入；仓库层直接改动患者仓库。
- 每类扰动必须可验证触发：只认注入器 verify 的实际落地证据，未触发用例不计分母。

## Consequences

- 扰动与 fenix 源码完全解耦：fenix 升级不破坏扰动注入，患者纯净性由通道隔离保证；后续扰动类 SPEC（如 add-context-disturbance-layer）在 `evaluation/faults/` 包内扩展即可，不新增通道。
- 代价一：代理引入 wallclock 延迟，运行记录必须携带代理开销并在指标口径中扣除，否则计时指标被通道污染。
- 代价二：每类扰动须自带触发校验与基线归因力检查（基线即成立的注入按 untriggered 处理），目录维护成本落在 `FAULT_CATALOG` 单源上。
