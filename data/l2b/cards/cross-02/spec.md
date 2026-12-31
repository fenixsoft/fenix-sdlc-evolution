# 重试与指标编织（cross-02）

> L2 绿地需求卡 · cross 族 · 档位 low（预期验证场景 3 条 REQ）。本卡为刻意不完整的真实风格需求：行为以满足 REQ 全集为准，由隐藏测试最终验收。

## 背景

外部调用包装器要把重试和指标编织到一起：每次调用留计数、重试留痕、耗尽显式失败。遗留指标模块（metrics_legacy.py，见 seed/）的键名各自为政，这次按 `<name>.<outcome>` 规范收口。

## 固定契约（隐藏测试绑定面）

- 交付模块 `resilience.py`（顶层单文件，自包含，不 import seed）。
- `Registry`：`incr(key, n=1)` 与 `get(key)`（缺省 0）。
- `call_with_retry(fn, registry, name, attempts=3, sleep=None)`：fn 无参可调用；sleep 为 callable(attempt)（1 起的重试序号）。
- 指标键：`<name>.calls` / `<name>.success` / `<name>.retries` / `<name>.failures`。
- `RetryError(name, attempts)`：属性 name / attempts。

## 需求

- **REQ-1** 成功路径：fn 结果原样返回；calls 与 success 各 +1。
- **REQ-2** 重试路径：先抛后成功 → calls +2、retries +1、success +1，且注入 sleep 收到尝试序号 1。
- **REQ-3** 耗尽路径：连续 attempts 次失败 → calls 累加 attempts、failures +1，抛 `RetryError`（name 与 attempts 属性正确）；无中间 success。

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
