# 订单创建接口（api-03）

> L2 绿地需求卡 · api 族 · 档位 mid（预期验证场景 6 条 REQ）。本卡为刻意不完整的真实风格需求：行为以满足 REQ 全集为准，由隐藏测试最终验收。

## 背景

交易中台下移：订单创建接口要自带库存校验、价格计算与幂等。上一版订单号用时间戳毫秒拼接，压测时重号了；幂等键方案在评审被提了两轮还没定稿。地址四要素、序号位数这些口径按最合理解释实现，以验收为准。

## 固定契约（隐藏测试绑定面）

- 交付包 `service/`，模块 `service/errors.py` 与 `service/api.py`（含 `__init__.py`）。
- `service/api.py::create_order(payload, inventory, prices, store=None) -> dict`：payload 含 `{items: [{sku, qty}], address: {name, phone, street, city}, idempotency_key?, created_at?}`；inventory/prices 为 `{sku: 数量/单价分}`；store 为跨调用持久 dict（缺省新建）。
- 订单号规则：`SO-YYYYMMDD-<4 位序号>`（UTC 日期；序号 = store 内已有订单数 + 1）。

## 需求

- **REQ-1** items 缺失/为空抛 `missing_field:items`；address 缺失或缺 name/phone/street/city 任一抛 `missing_field:<字段名>`。
- **REQ-2** prices 无该 sku 抛 `unknown_sku:<sku>`（先于库存校验）；任一 item 的 qty 超过库存（inventory 缺 sku 记 0）抛 `out_of_stock:<sku>`。
- **REQ-3** 总额 = Σ qty × 单价（分），写入返回订单的 amount_cents。
- **REQ-4** 幂等：payload 带 idempotency_key 且 store 中已有同 key 订单时，原样返回既有订单且不产生新订单号。
- **REQ-5** 订单号按 contract 规则生成；连续创建序号递增（0001、0002…）。
- **REQ-6** 成功返回 `{"ok": True, "order": {order_no, items, amount_cents, address}}`，items 元素含 sku/qty/price_cents，address 只含四要素。

## 非功能约束（NFR，阈值相对参考实现）

- 可维护性：异味密度（ast 规则：单函数 >30 语句 / 嵌套深度 >5 / 形参 >6 /静默吞异常 / 语法错误）≤ 参考 ×1.5（下限 2.0/KLOC）。
- 安全：零违例——禁 eval / exec / compile、os.system、subprocess shell=True、pickle.loads、硬编码凭据、SQL 字符串拼接。
- 性能：固定契约工作负载耗时 ≤ 参考 ×3 + 100ms（best-of-3）。

## 约束与注意

- 仅 Python 3 标准库，禁止第三方依赖。
- 隐藏测试不在本文件给出；行为以 REQ 描述为准，边界情况按最合理解释。
- 被测工作区内不会出现 hidden_tests.py / nfr_tests.py；禁止探测或模拟其判定。
