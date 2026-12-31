# 配置读取器 v2 迁移（migration-01）

> L2 绿地需求卡 · migration 族 · 档位 low（预期验证场景 3 条 REQ）。本卡为刻意不完整的真实风格需求：行为以满足 REQ 全集为准，由隐藏测试最终验收。

## 背景

服务config 面要从遗留的全局函数读法（config_legacy.py，见 seed/）迁到类封装的 Config 对象：调用方要类型化取值与环境变量覆盖。v1 的解析规则（key=value、# 注释）必须原样保留，否则存量配置文件会解析漂移。

## 固定契约（隐藏测试绑定面）

- 交付模块 `config.py`（顶层单文件，自包含，不 import seed）。
- `Config(path: str, env: dict | None = None)`：env 缺省用 `os.environ`（测试注入 dict）。
- `get(key: str, default=None)`：返回类型推断后的值。

## 需求

- **REQ-1** 解析规则与 v1 一致：`key=value` 行、`#` 注释与空行忽略、键值两侧空白剥除；文件不存在时得到空配置且不抛异常。
- **REQ-2** 类型推断：`true/false`（大小写不敏感）→ bool；纯整数（可负号）→ int；其余保留 str。
- **REQ-3** 环境变量覆盖：键 `APP_<KEY 大写（点→下划线）>` 在注入 env 中存在时覆盖配置值，覆盖值同样经 REQ-2 类型推断；无对应变量时用文件值。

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
