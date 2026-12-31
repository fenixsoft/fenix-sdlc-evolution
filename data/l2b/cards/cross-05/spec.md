# 小型数据同步器（cross-05）

> L2 绿地需求卡 · cross 族 · 档位 high（预期验证场景 9 条 REQ）。本卡为刻意不完整的真实风格需求：行为以满足 REQ 全集为准，由隐藏测试最终验收。

## 背景

内部工具的数据搬运要从遗留的一次性全量同步（sync_legacy.py，见 seed/）升级：转换、校验、幂等去重、死信、指标、审计、断点续传一次配齐。历史事故是中途失败整批重跑造成重复数据——这次把断点语义写死。

## 固定契约（隐藏测试绑定面）

- 交付包 `syncer/`（`__init__.py` / `engine.py`，自包含，不 import seed）。
- `Syncer(records: list, sink, state: dict, registry=None, audit=None, batch_size=2)`：sink 为 callable(list[dict]) -> int；state 为持久 dict；registry 提供 incr(key)；audit 为 callable(str)。
- `run(max_batches=None, resume=False) -> {"written", "skipped", "dead", "checkpoint"}`。
- state 键：`seen_ids`（list）、`checkpoint`（已处理批数）、`dead_letters`（list）。
- 指标键：`sync.records_total|written|dead|skipped`。

## 需求

- **REQ-1** 拉取-写入全链：全部有效记录分批经 sink 写出；run 返回的 written 等于 sink 实际收到的记录总数。
- **REQ-2** 转换：name 前后空白 trim 后写出；qty 缺失时补 1。
- **REQ-3** 校验与死信：无 id、trim 后空 name、qty 非 int（含 bool）的记录进死信不写 sink，dead 计数累加。
- **REQ-4** 幂等去重：id 已在 state.seen_ids（历史）或本 run 已写 → skipped 计数且不重复写；新写记录的 id 落 seen_ids。
- **REQ-5** 死信明细：每条死信以 `{"record": 原记录, "reason": "missing_id"|"missing_name"|"bad_qty"}` 追加到 state.dead_letters。
- **REQ-6** 指标：sync.records_total 按处理的记录数、written/dead/skipped 按各口径经 registry.incr 累加。
- **REQ-7** 审计：每处理完一批向 audit sink 写一行 JSON，恰含 `{"batch": 批号(1起), "written", "dead"}`。
- **REQ-8** 断点续传：state.checkpoint 记录已处理批数；run(max_batches=1) 只处理一批；resume=True 时从 checkpoint 之后继续；全部处理完 checkpoint == 总批数。
- **REQ-9** 结果口径：written + skipped + dead == 本次处理的记录数；checkpoint 为累计处理批数。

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
