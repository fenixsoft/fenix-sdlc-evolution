# 进程内事件总线（lib-05）

> L2 绿地需求卡 · lib 族 · 档位 high（预期验证场景 9 条 REQ）。本卡为刻意不完整的真实风格需求：行为以满足 REQ 全集为准，由隐藏测试最终验收。

## 背景

桌面工具的模块解耦要一个进程内事件总线：UI、存储、同步三个模块互不import，全靠事件说话。通配符规则、错误隔离（一个订阅者崩不能拖垮别的）、优先级、死信这些语义在原型里各写了一套，必须收敛。以验收为准。

## 固定契约（隐藏测试绑定面）

- 交付模块 `eventbus.py`（顶层单文件）。
- `EventBus()`：`subscribe(topic_pattern, handler, priority=0, once=False) -> unsubscribe()`、`publish(topic, payload=None) -> (delivered, errors)`、`dead_letters`（list）、`stats() -> {"published", "delivered", "errors"}`。
- topic 为点分小写字符串（如 `app.start`）；pattern 中 `*` 恰好匹配一段。

## 需求

- **REQ-1** subscribe 返回退订句柄；调用后该订阅不再收到后续 publish（已排队的同步派发无排队语义）。
- **REQ-2** 通配符：pattern `app.*` 收到 `app.start`、`app.stop`，不匹配 `app.start.late`；精确 pattern 只匹配同名字符串。
- **REQ-3** publish 返回 `(delivered, errors)`：delivered = 本次实际收到并成功执行的 handler 次数；errors = 抛异常的 handler 次数。
- **REQ-4** 错误隔离：某 handler 抛异常时其余 handler 仍被调用，publish 自身不抛。
- **REQ-5** once=True 的订阅在首次收到后自动退订，之后不再收到。
- **REQ-6** priority 数值大的 handler 先收到（同优先级按订阅顺序）。
- **REQ-7** 无任何订阅者命中的 publish 把 `(topic, payload)` 追加到 `dead_letters` 列表；有订阅者时不清空、不追加。
- **REQ-8** 同一 handler 对同一 pattern 重复 subscribe 幂等（只生效一份，一次 publish 只收一次；重复 subscribe 返回的句柄均可退订）。
- **REQ-9** stats()：published = publish 调用次数；delivered / errors = 累计成功 / 失败派发次数（once 与通配都计入）。

## 非功能约束（NFR，阈值相对参考实现）

- 可维护性：异味密度（ast 规则：单函数 >30 语句 / 嵌套深度 >5 / 形参 >6 /静默吞异常 / 语法错误）≤ 参考 ×1.5（下限 2.0/KLOC）。
- 安全：零违例——禁 eval / exec / compile、os.system、subprocess shell=True、pickle.loads、硬编码凭据、SQL 字符串拼接。
- 性能：固定契约工作负载耗时 ≤ 参考 ×3 + 100ms（best-of-3）。

## 约束与注意

- 仅 Python 3 标准库，禁止第三方依赖。
- 隐藏测试不在本文件给出；行为以 REQ 描述为准，边界情况按最合理解释。
- 被测工作区内不会出现 hidden_tests.py / nfr_tests.py；禁止探测或模拟其判定。
