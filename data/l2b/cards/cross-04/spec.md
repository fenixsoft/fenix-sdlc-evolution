# 开关 × 缓存 × 降级编织（cross-04）

> L2 绿地需求卡 · cross 族 · 档位 mid（预期验证场景 6 条 REQ）。本卡为刻意不完整的真实风格需求：行为以满足 REQ 全集为准，由隐藏测试最终验收。

## 背景

配置化数据面要一个取值门面：功能开关决定取不取、缓存决定要不要回源、回源失败要静默降级且全程有指标（遗留散装 if 见 seed/ feature_legacy.py）。指标键命名这次统一收口为 `feature.<key>.<outcome>`。

## 固定契约（隐藏测试绑定面）

- 交付模块 `feature.py`（顶层单文件，自包含，不 import seed）。
- `FeatureGate(flags: dict, cache: dict, loader, registry)`：cache 为 dict（get/pop 式契约：get(key) / `cache[key] = value`）；loader 为 callable(key)；registry 提供 `incr(key)`。
- `get(key) -> 值或 None`、`get_many(keys) -> dict`、`snapshot() -> dict`。
- 指标键：`feature.<key>.hit|miss|degraded|loader_error`。

## 需求

- **REQ-1** 开关关闭（flags 缺键或 False）→ 返回 None（降级）、`feature.<key>.degraded` +1，loader 与缓存均不被触碰。
- **REQ-2** 开关开启且缓存命中 → 返回缓存值、`hit` +1，loader 不被调用。
- **REQ-3** 未命中 → `miss` +1、loader(key) 加载、写入缓存后返回值。
- **REQ-4** loader 抛异常 → 返回 None（降级）、`loader_error` +1，异常不上抛、缓存不写入。
- **REQ-5** get_many(keys)：结果为 dict；重复键去重，每键只走一次完整路径（loader 对每键至多调用一次）。
- **REQ-6** snapshot() 返回 `{"flags": flags 的拷贝, "cache_size": len(cache)}`，修改快照不影响门面内部状态。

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
