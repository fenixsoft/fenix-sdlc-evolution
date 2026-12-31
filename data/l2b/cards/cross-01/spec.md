# 配置驱动的日志组件（cross-01）

> L2 绿地需求卡 · cross 族 · 档位 low（预期验证场景 3 条 REQ）。本卡为刻意不完整的真实风格需求：行为以满足 REQ 全集为准，由隐藏测试最终验收。

## 背景

桌面工具的日志要从遗留的全局 print（appcore_legacy.py，见 seed/）升级为配置驱动：级别阈值与输出格式都从配置来，测试环境要能注入流。产品只提了「线上 INFO，排查问题时能开 DEBUG」，JSON 行格式是平台组口头要的——细节以验收为准。

## 固定契约（隐藏测试绑定面）

- 交付模块 `appcore/logging.py`（包 `appcore/`，自包含，不 import seed）。
- `setup_logging(config: dict, stream=None) -> Logger`；config 键 `{level?: str, format?: "text"|"json"}`；stream 缺省 sys.stdout。
- `Logger.log(level: str, message: str)`；level ∈ DEBUG/INFO/WARNING/ERROR。
- text 行格式：`LEVEL message`；json 行：单个 JSON 对象 `{"level": .., "msg": ..}`（ensure_ascii=False）。

## 需求

- **REQ-1** 级别过滤：严重度序 DEBUG<INFO<WARNING<ERROR；低于配置级别的调用不写 stream，等于或高于则写入。
- **REQ-2** 两种格式：text 输出 `LEVEL message` 行；json 输出单行 JSON 对象，恰含 level 与 msg 两键，中文不转义。
- **REQ-3** 缺省与防御：config 缺 level 按 INFO、缺 format 按 text；未知 level 值（构造时）抛 `ValueError("unknown_level:<值>")`。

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
