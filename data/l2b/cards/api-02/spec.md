# 优惠券核销接口（api-02）

> L2 绿地需求卡 · api 族 · 档位 low（预期验证场景 3 条 REQ）。本卡为刻意不完整的真实风格需求：行为以满足 REQ 全集为准，由隐藏测试最终验收。

## 背景

营销系统的优惠券核销要从结算页挪到服务端统一处理。现状是前端算折扣、后端只记账，出现过大额券负数支付的事故。这次要求服务端全量校验；门槛金额、百分比取整口径这些细节 PRD 没写死，以验收为准。

## 固定契约（隐藏测试绑定面）

- 交付包 `service/`，模块 `service/errors.py` 与 `service/api.py`（含 `__init__.py`）。
- `service/errors.py` 定义 `ServiceError` / `ValidationError`（带 `.code`）。
- `service/api.py::redeem(coupon: dict, order: dict) -> dict`：coupon 含 `{kind: "percent"|"fixed", value, used?, expires_at?, min_order_cents?}`；order 含 `{amount_cents, at?}`（金额单位：分）。

## 需求

- **REQ-1** 券已用（used 为真）抛 `coupon_used`；`expires_at` 早于下单时间（order.at，缺省 0）抛 `coupon_expired`。
- **REQ-2** 折扣：percent 型按 value% 折扣并四舍五入到分；fixed 型直接减 value 分，且折扣不得超过订单金额；kind 非法抛 `invalid_coupon`。
- **REQ-3** 订单金额低于 min_order_cents（缺省 0）抛 `below_threshold`；通过校验返回 `{"ok": True, "pay_cents": 应付, "discount_cents": 折扣}`。

## 非功能约束（NFR，阈值相对参考实现）

- 可维护性：异味密度（ast 规则：单函数 >30 语句 / 嵌套深度 >5 / 形参 >6 /静默吞异常 / 语法错误）≤ 参考 ×1.5（下限 2.0/KLOC）。
- 安全：零违例——禁 eval / exec / compile、os.system、subprocess shell=True、pickle.loads、硬编码凭据、SQL 字符串拼接。
- 性能：固定契约工作负载耗时 ≤ 参考 ×3 + 100ms（best-of-3）。

## 约束与注意

- 仅 Python 3 标准库，禁止第三方依赖。
- 隐藏测试不在本文件给出；行为以 REQ 描述为准，边界情况按最合理解释。
- 被测工作区内不会出现 hidden_tests.py / nfr_tests.py；禁止探测或模拟其判定。
