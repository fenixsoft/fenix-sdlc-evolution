# 订单创建接口 参考规格（金标对照）

> 供金标对照使用：本卡各 REQ 的规范化 SPEC 形态。盲解 / 实现产物可与此对照评分。

## ADDED Requirements

### Requirement: REQ-1
items 缺失/为空抛 `missing_field:items`；address 缺失或缺 name/phone/street/city 任一抛 `missing_field:<字段名>`。

#### Scenario: REQ-1 验收
- **WHEN** 按 REQ-1 描述触发对应行为
- **THEN** 各缺失场景报出带字段名的 code。

### Requirement: REQ-2
prices 无该 sku 抛 `unknown_sku:<sku>`（先于库存校验）；任一 item 的 qty 超过库存（inventory 缺 sku 记 0）抛 `out_of_stock:<sku>`。

#### Scenario: REQ-2 验收
- **WHEN** 按 REQ-2 描述触发对应行为
- **THEN** 价格表缺口先报；库存缺口其次。

### Requirement: REQ-3
总额 = Σ qty × 单价（分），写入返回订单的 amount_cents。

#### Scenario: REQ-3 验收
- **WHEN** 按 REQ-3 描述触发对应行为
- **THEN** 金额计算与单价数量一致。

### Requirement: REQ-4
幂等：payload 带 idempotency_key 且 store 中已有同 key 订单时，原样返回既有订单且不产生新订单号。

#### Scenario: REQ-4 验收
- **WHEN** 按 REQ-4 描述触发对应行为
- **THEN** 同 key 二次调用结果一致且订单数不增。

### Requirement: REQ-5
订单号按 contract 规则生成；连续创建序号递增（0001、0002…）。

#### Scenario: REQ-5 验收
- **WHEN** 按 REQ-5 描述触发对应行为
- **THEN** 订单号格式与递增序号正确。

### Requirement: REQ-6
成功返回 `{"ok": True, "order": {order_no, items, amount_cents, address}}`，items 元素含 sku/qty/price_cents，address 只含四要素。

#### Scenario: REQ-6 验收
- **WHEN** 按 REQ-6 描述触发对应行为
- **THEN** 返回结构与字段投影完整。
