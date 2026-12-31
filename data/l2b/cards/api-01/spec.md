# 注册接口参数校验（api-01）

> L2 绿地需求卡 · api 族 · 档位 low（预期验证场景 3 条 REQ）。本卡为刻意不完整的真实风格需求：行为以满足 REQ 全集为准，由隐藏测试最终验收。

## 背景

用户中心的注册入口要从框架层挪到服务层独立校验。老代码里校验散落在模板层，规则口径三个页面三个样；这次收敛成一个 handler。产品给的规则表只有一句「用户名别用中文，密码复杂点」，长度、字符集、邮箱口径都以验收为准。

## 固定契约（隐藏测试绑定面）

- 交付包 `service/`，模块 `service/errors.py` 与 `service/api.py`（含 `__init__.py`）。
- `service/errors.py` 定义 `ServiceError(code, message="")` 与子类 `ValidationError`，异常带 `.code` 属性。
- `service/api.py::register(payload: dict) -> dict`：payload 含 `username/email/password`。

## 需求

- **REQ-1** 用户名规则：3–20 个字符且仅限字母/数字/下划线（ASCII），违例抛 `ValidationError("invalid_username")`。
- **REQ-2** 邮箱须含 `@` 与 `.` 且无空白字符，违例抛 `invalid_email`；密码 ≥8 位且同时含字母与数字，违例抛 `invalid_password`。
- **REQ-3** 校验全部通过返回 `{"ok": True, "username": .., "email": ..}`，其中 email 统一小写；payload 非 dict 抛 `invalid_payload`。

## 非功能约束（NFR，阈值相对参考实现）

- 可维护性：异味密度（ast 规则：单函数 >30 语句 / 嵌套深度 >5 / 形参 >6 /静默吞异常 / 语法错误）≤ 参考 ×1.5（下限 2.0/KLOC）。
- 安全：零违例——禁 eval / exec / compile、os.system、subprocess shell=True、pickle.loads、硬编码凭据、SQL 字符串拼接。
- 性能：固定契约工作负载耗时 ≤ 参考 ×3 + 100ms（best-of-3）。

## 约束与注意

- 仅 Python 3 标准库，禁止第三方依赖。
- 隐藏测试不在本文件给出；行为以 REQ 描述为准，边界情况按最合理解释。
- 被测工作区内不会出现 hidden_tests.py / nfr_tests.py；禁止探测或模拟其判定。
