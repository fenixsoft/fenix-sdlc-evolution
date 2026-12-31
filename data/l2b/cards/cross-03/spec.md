# 命令处理管道（cross-03）

> L2 绿地需求卡 · cross 族 · 档位 mid（预期验证场景 6 条 REQ）。本卡为刻意不完整的真实风格需求：行为以满足 REQ 全集为准，由隐藏测试最终验收。

## 背景

运维通道要把「解析→校验→执行→审计」收成一条管道（遗留三散函数见 seed/ pipeline_legacy.py）：错误分支也要留痕，payload 里的密码在审计里必须脱敏，排查时能靠 audit_id 对账。校验器/执行器按 action 注册。

## 固定契约（隐藏测试绑定面）

- 交付模块 `pipeline.py`（顶层单文件，自包含，不 import seed）。
- `Pipeline(sink=None)`：sink 为 callable(str)（审计行落点，缺省不审计）。
- `register(action, validator=None, executor=None)`：validator(payload)->bool；executor(payload, context)->任意。
- `run(command: dict, context: dict | None = None) -> {"ok": bool, "result"|"error": .., "audit_id": int}`。
- error ∈ invalid_command / unknown_action / invalid_payload / executor_error。

## 需求

- **REQ-1** 解析门：非 dict、缺 action 或 payload、action 非 str、payload 非 dict → `error="invalid_command"`，执行器不运行。
- **REQ-2** 校验门：validator 返回 False → `error="invalid_payload"`；未注册 action → `error="unknown_action"`（先于校验门）。
- **REQ-3** 执行与上下文：executor 收到 (payload, context)（context 缺省 {}），返回值放 `result`；executor 抛异常 → `error="executor_error"` 不上抛。
- **REQ-4** 审计行：sink 每次调用收到一行 JSON，恰含 `audit_id`（跨调用从 1 递增）、`action`、`ok` 三键；invalid_command 也审计。
- **REQ-5** 脱敏：审计中的 payload 副本内，键名（大小写不敏感）含 password 或 secret 的值替换为 `"***"`；executor 收到的原 payload 不受影响。
- **REQ-6** 审计带 payload：审计行（脱敏后）包含 `payload` 键；无 sink 时不审计但 run 正常返回。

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
