# TTL 缓存容器（lib-04）

> L2 绿地需求卡 · lib 族 · 档位 mid（预期验证场景 6 条 REQ）。本卡为刻意不完整的真实风格需求：行为以满足 REQ 全集为准，由隐藏测试最终验收。

## 背景

配置热更新层要一个带存活时间的缓存，避免每请求重读远端。过期语义（惰性还是主动清理）、命中统计口径、容量淘汰顺序在 code review 里被要求写死文档——这张卡就是口径本身，以验收为准。

## 固定契约（隐藏测试绑定面）

- 交付模块 `ttlcache.py`（顶层单文件）。
- `TTLCache(capacity: int, ttl_seconds: float, clock=time.monotonic)`。
- `get(key, default=None)`、`put(key, value)`、`hits` / `misses`（int 属性）、`purge() -> int`（清过期，返回清除数）、`remaining_ttl(key) -> float`（不存在或已过期为 0）、`__len__`。

## 需求

- **REQ-1** put 后在 ttl 内 get 命中返回值；时钟推进超 ttl 后 get 返回 default（缺省 None）且不计入命中。
- **REQ-2** 对同一键 put 是覆盖值并重置其过期时间（以最新 put 的时刻起算）。
- **REQ-3** 命中统计：get 命中 hits+1，未命中（含已过期）misses+1，两计数器只增不减。
- **REQ-4** 容量上限：先清理已过期项，仍超容量时按「最早插入」淘汰存活项。
- **REQ-5** purge() 显式清除全部已过期项并返回清除数量；未过期项不受影响。
- **REQ-6** remaining_ttl(key)：存活项返回「过期时刻 − 当前时刻」秒数；不存在或已过期返回 0。

## 非功能约束（NFR，阈值相对参考实现）

- 可维护性：异味密度（ast 规则：单函数 >30 语句 / 嵌套深度 >5 / 形参 >6 /静默吞异常 / 语法错误）≤ 参考 ×1.5（下限 2.0/KLOC）。
- 安全：零违例——禁 eval / exec / compile、os.system、subprocess shell=True、pickle.loads、硬编码凭据、SQL 字符串拼接。
- 性能：固定契约工作负载耗时 ≤ 参考 ×3 + 100ms（best-of-3）。

## 约束与注意

- 仅 Python 3 标准库，禁止第三方依赖。
- 隐藏测试不在本文件给出；行为以 REQ 描述为准，边界情况按最合理解释。
- 被测工作区内不会出现 hidden_tests.py / nfr_tests.py；禁止探测或模拟其判定。
