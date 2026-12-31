# 附件上传元数据接口（api-05）

> L2 绿地需求卡 · api 族 · 档位 high（预期验证场景 9 条 REQ）。本卡为刻意不完整的真实风格需求：行为以满足 REQ 全集为准，由隐藏测试最终验收。

## 背景

网盘组的附件元数据服务要补齐安全与配额逻辑：历史上出现过路径穿越写的文件、超限传的 2GB 大文件，还有同内容重复存储浪费空间。这轮把类型白名单、大小预算、去重、配额、生命周期一次做齐。批量与去重的交互细节以验收为准。

## 固定契约（隐藏测试绑定面）

- 交付包 `service/`，模块 `service/errors.py` 与 `service/api.py`（含 `__init__.py`）。
- `service/api.py::register_attachment(payload: dict, state: dict) -> dict`：payload 含 `{owner, filename, content_type, size_bytes, content?, sha256?, created_at?, retention_days?, quota_bytes?}`；state 持久 dict（attachments / by_sha / quota_bytes）。
- `service/api.py::register_batch(items: list, state: dict) -> dict`。

## 需求

- **REQ-1** 元数据必填：owner / filename / content_type / size_bytes 缺失或空抛 `missing_field:<键名>`。
- **REQ-2** 类型白名单 `{image/png, image/jpeg, application/pdf, text/plain}`，其余抛 `unsupported_type`。
- **REQ-3** 大小预算：size_bytes 非 int 或 ≤0 抛 `invalid_size`；> 10MB 抛 `too_large`。
- **REQ-4** 去重：sha256（缺省对 content 计算）已在 state.by_sha 时返回既有记录，`duplicate: True`，不新增记录。
- **REQ-5** 配额：同一 owner 已占用 + 本次 > quota_bytes（payload 或 state 提供）抛 `quota_exceeded`；未提供配额则不限。
- **REQ-6** 存储路径 `path = {owner}/{sha 前 2 位}/{sha}`；filename 中的路径分隔符与白名单外字符归一为 `_`（防路径穿越）。
- **REQ-7** 生命周期：记录含 created_at 与 purge_after = created_at + retention_days×86400（retention_days 缺省 30）。
- **REQ-8** 批量：register_batch 单批 >50 抛 `batch_too_large` 且 state 完全不变（原子性）；≤50 全部落盘。
- **REQ-9** 成功返回 `{"ok": True, "duplicate": False, "attachment": {..}}`；attachment 含 id（`att-` + 5 位递增序号）、path、sha256、owner、size_bytes。

## 非功能约束（NFR，阈值相对参考实现）

- 可维护性：异味密度（ast 规则：单函数 >30 语句 / 嵌套深度 >5 / 形参 >6 /静默吞异常 / 语法错误）≤ 参考 ×1.5（下限 2.0/KLOC）。
- 安全：零违例——禁 eval / exec / compile、os.system、subprocess shell=True、pickle.loads、硬编码凭据、SQL 字符串拼接。
- 性能：固定契约工作负载耗时 ≤ 参考 ×3 + 100ms（best-of-3）。

## 约束与注意

- 仅 Python 3 标准库，禁止第三方依赖。
- 隐藏测试不在本文件给出；行为以 REQ 描述为准，边界情况按最合理解释。
- 被测工作区内不会出现 hidden_tests.py / nfr_tests.py；禁止探测或模拟其判定。
