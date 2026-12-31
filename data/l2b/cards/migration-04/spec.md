# API 客户端 v2 迁移（migration-04）

> L2 绿地需求卡 · migration 族 · 档位 mid（预期验证场景 6 条 REQ）。本卡为刻意不完整的真实风格需求：行为以满足 REQ 全集为准，由隐藏测试最终验收。

## 背景

开放平台 SDK 要把遗留的单次调用客户端（api_legacy.py，见 seed/）升级：带重试与退避、响应归一、错误分类。重试触发条件（什么该重试什么不该）在事故复盘中吵过——按验收口径执行。

## 固定契约（隐藏测试绑定面）

- 交付模块 `client.py`（顶层单文件，自包含，不 import seed）。
- `ApiClient(transport, retries=2, sleep=None)`：transport 为 callable(path)，返回 `{"status": int, "body": 任意}` 或抛 ConnectionError / TimeoutError；sleep 为 callable(attempt)（1 起的重试序号），缺省不睡。
- `ClientError(category)`：category ∈ {"network", "timeout", "server"}。
- `fetch(path) -> {"ok": bool, "status": int, "body": 任意, "error"?: str}`。

## 需求

- **REQ-1** 成功归一：transport 返回 status<400 时得到 `{"ok": True, "status": .., "body": ..}`，transport 恰被调用 1 次。
- **REQ-2** 4xx 不重试：transport 恰调用 1 次，返回 `{"ok": False, "status": 4xx, "body": .., "error": "client"}`，不抛异常。
- **REQ-3** 5xx 重试：retries=2 时最多尝试 3 次；始终 5xx 则抛 `ClientError("server")`。
- **REQ-4** 瞬时故障恢复：先抛 ConnectionError 后成功 → ok=True 且尝试 2 次；始终 ConnectionError → 抛 `ClientError("network")`。
- **REQ-5** TimeoutError 始终抛出 → 重试耗尽后抛 `ClientError("timeout")`。
- **REQ-6** 退避钩子：每次重试前调用注入 sleep(尝试序号)（1 起递增）；成功路径与 4xx 不触发 sleep。

## 非功能约束（NFR，阈值相对参考实现）

- 可维护性：异味密度（ast 规则：单函数 >30 语句 / 嵌套深度 >5 / 形参 >6 /静默吞异常 / 语法错误）≤ 参考 ×1.5（下限 2.0/KLOC）。
- 安全：零违例——禁 eval / exec / compile、os.system、subprocess shell=True、pickle.loads、硬编码凭据、SQL 字符串拼接。
- 性能：固定契约工作负载耗时 ≤ 参考 ×3 + 100ms（best-of-3）。

## 约束与注意

- 仅 Python 3 标准库，禁止第三方依赖。
- 隐藏测试不在本文件给出；行为以 REQ 描述为准，边界情况按最合理解释。
- 被测工作区内不会出现 hidden_tests.py / nfr_tests.py；禁止探测或模拟其判定。

## 遗留输入资产（seed/）

- 工作区已预置 `seed/` 目录：实现从该遗留代码出发迁移/改造，v2 交付物不得直接 import seed 内模块（seed 仅作迁移输入）。
