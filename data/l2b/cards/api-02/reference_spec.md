# 优惠券核销接口 参考规格（金标对照）

> 供金标对照使用：本卡各 REQ 的规范化 SPEC 形态。盲解 / 实现产物可与此对照评分。

## ADDED Requirements

### Requirement: REQ-1
券已用（used 为真）抛 `coupon_used`；`expires_at` 早于下单时间（order.at，缺省 0）抛 `coupon_expired`。

#### Scenario: REQ-1 验收
- **WHEN** 按 REQ-1 描述触发对应行为
- **THEN** used / 过期两个状态分别报出对应 code。

### Requirement: REQ-2
折扣：percent 型按 value% 折扣并四舍五入到分；fixed 型直接减 value 分，且折扣不得超过订单金额；kind 非法抛 `invalid_coupon`。

#### Scenario: REQ-2 验收
- **WHEN** 按 REQ-2 描述触发对应行为
- **THEN** 两种券型折扣正确，应付不为负，非法券型报 invalid_coupon。

### Requirement: REQ-3
订单金额低于 min_order_cents（缺省 0）抛 `below_threshold`；通过校验返回 `{"ok": True, "pay_cents": 应付, "discount_cents": 折扣}`。

#### Scenario: REQ-3 验收
- **WHEN** 按 REQ-3 描述触发对应行为
- **THEN** 门槛不足拦截；成功结构三字段齐备。
