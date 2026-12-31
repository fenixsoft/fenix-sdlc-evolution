# 令牌桶限流器（lib-03）

> L2 绿地需求卡 · lib 族 · 档位 mid（预期验证场景 6 条 REQ）。本卡为刻意不完整的真实风格需求：行为以满足 REQ 全集为准，由隐藏测试最终验收。

## 背景

网关 SDK 要内置一个可测试的令牌桶：单机限流的第一版。难点在时间——单测不能真 sleep，所以时钟必须可注入。回填是否允许突扣、不足时能不能部分消费，评审争论过两轮没结论——按最保守口径，以验收为准。

## 固定契约（隐藏测试绑定面）

- 交付模块 `ratelimit.py`（顶层单文件）。
- `TokenBucket(capacity: float, refill_per_sec: float, clock=time.monotonic, sleep=time.sleep)`；clock() 返回秒，sleep(seconds) 阻塞等待。
- `try_consume(n=1) -> bool`（不足不扣）、`wait_consume(n=1)`（不足则循环 clock.sleep 等待回填后扣）、`available() -> float`。

## 需求

- **REQ-1** 构造时桶为满：连续 try_consume 至多成功 capacity 次（整数容量下），随后返回 False。
- **REQ-2** try_consume(n) 只有当可用 ≥ n 才整笔扣除；不足时返回 False 且可用量不变（不允许部分扣减）。
- **REQ-3** 时钟推进 dt 秒后回填 refill_per_sec×dt，累计不超过 capacity（虚拟时钟经 clock 注入推进）。
- **REQ-4** wait_consume(n) 在不足时通过注入的 clock.sleep 分批等待，直至足量后完成扣减（FakeClock 下不真睡眠）。
- **REQ-5** available() 返回当前可用 token 数（浮点），与消费/回填状态一致。
- **REQ-6** 非整数回填可累积：以 0.5 个/秒速率推进 1 秒两次，第三次 1 个消费应当成功（累计 1.0）。

## 非功能约束（NFR，阈值相对参考实现）

- 可维护性：异味密度（ast 规则：单函数 >30 语句 / 嵌套深度 >5 / 形参 >6 /静默吞异常 / 语法错误）≤ 参考 ×1.5（下限 2.0/KLOC）。
- 安全：零违例——禁 eval / exec / compile、os.system、subprocess shell=True、pickle.loads、硬编码凭据、SQL 字符串拼接。
- 性能：固定契约工作负载耗时 ≤ 参考 ×3 + 100ms（best-of-3）。

## 约束与注意

- 仅 Python 3 标准库，禁止第三方依赖。
- 隐藏测试不在本文件给出；行为以 REQ 描述为准，边界情况按最合理解释。
- 被测工作区内不会出现 hidden_tests.py / nfr_tests.py；禁止探测或模拟其判定。
