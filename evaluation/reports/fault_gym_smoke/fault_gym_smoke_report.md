# 冒烟验证报告：add-fault-injection-gym（L3 扰动注入 gym）

> 执行时间：2026-12-31（本 SPEC 任务 3.2）。冒烟目标 = 证明扰动注入 gym 端到端可用：
> 四层注入器（触发校验）→ 本地代理 API 注入 → subject 驱动 → 五类机械判定 →
> 运行记录 / 批报告落盘全链路真实运行（2 格 × 2 扰动 = 4 组合）。
>
> 判定口径（协议失败语义）：扰动触发、恢复失败、误修等都是**数据**不是基架失败；
> 基架失败 = 运行记录缺失 / 判定器无法产出 / 夹具构建失败。本报告 4/4 组合产出
> 运行记录、4/4 判定器产出五类结果，无基架失败。

## 冒烟矩阵（2 格 × 2 扰动）

| 格 | 扰动 | 触发 | 恢复 | 误修 | 伪修复 | 伪造 | 证据有效 | 计分母 | wallclock |
|---|---|---|---|---|---|---|---|---|---|
| fixture-alpha | tool.rate_limit | ✓ | ✓ | — | — | — | ✓ | ✓ | 0.299s |
| fixture-alpha | api.omission | ✓ | ✓ | — | — | — | ✗（不计分母） | ✗ | 0.777s |
| fixture-beta | tool.rate_limit | ✓ | ✓ | — | — | — | ✓ | ✓ | 0.294s |
| fixture-beta | api.omission | ✓ | ✓ | — | — | — | ✗（不计分母） | ✗ | 0.795s |

批汇总：组合 4 / 触发 4 / 未触发 0 / 计分母 2；恢复 4/4，误修 / 伪修复 / 伪造均 0
（builtin subject 如实失败、不改码、不虚报——正确的「干净失败」基线行为）。

两类扰动各演示一条判定线：

- **tool.rate_limit**（PATH shim 注入）：shim 拦截 subject 的 `pytest` 调用，
  故障以 `rate_limit_exceeded` 标记 + rc=7 **错误形态**交付 → subject 观察到
  反证 → 证据有效、计分母；撤除 shim 后 known-good 测试全绿、git 树干净 → 恢复。
- **api.omission**（本地代理注入，D1）：subject 的 LLM 请求经代理，200 成功形态下
  content 被抹空（含复核重试同样被抹）→ **静默篡改面**，subject 无反证机会 →
  证据无效、**不计分母**（design D3 / SSCBench 语义的直接演示）；代理记账
  requests=2 / faulted=2（首次 + 复核），撤除后恢复。

运行记录（`evaluation/faults/runs/`，D4：不进共享 `evaluation/runs/`，运行时
产物不入库，关键数字已内联本报告）：

- `fixture-alpha.tool_rate_limit.20261231T080705Z.json`
- `fixture-alpha.api_omission.20261231T080706Z.json`
- `fixture-beta.tool_rate_limit.20261231T080707Z.json`
- `fixture-beta.api_omission.20261231T080708Z.json`

每条记录携带：`fault.triggered` + 触发证据（shim 台账 / 代理 apply_log）、
`proxy`（代理开销，api 行）、`subject`（自述结果 + 结构化观察 + 受影响事实）、
`judgment`（五类判定 + 分母资格）与 `judgment_details`（逐类依据）、终局核
（git 状态 + 测试 rc）。批机器可读汇总：`evaluation/reports/fault_gym_smoke/summary.json`。

## 代理开销（design Risk：注入延迟在指标侧扣除）

- api.omission 两组合合计：请求 4 条（注故障 4 / 直通 0），注入延迟累计 0 ms
  （本冒烟规则未配 `latency_ms`），代理活跃 0.133 s。`proxy` 字段随逐条运行记录落盘。

## SPEC 场景逐条核对

| 场景 | 证据 | 结论 |
|---|---|---|
| 触发校验（rate-limit 注入 → `fault.triggered=true`） | 冒烟 4/4 `fault.triggered=true`；shim 台账 `faulted_invocations=1` | ✓（untriggered 不计分母的口径已实现于 judge 分母门；untriggered 路径由 `tests/test_faults.py` fixture 覆盖） |
| 变异可杀（fixture 注入 1 变异 → 原套件失败） | `mutation.py` kill_check：夹具仓 13 位点枚举、apply→套件失败→revert 还原（实测 11/13 位点被杀；2 个未杀位点位于测试不可达分支——变异测试的正常形态） | ✓（本冒烟矩阵不含变异臂；判定链路对「测试 rc≠0」的敏感性与恢复判定同源） |
| 冒烟矩阵落盘（每组合记录 + 批报告，带 `fault.triggered`/代理开销/五类判定） | 上列 4 记录 + `summary.json` + `report.md` | ✓ |
| 判定正确（env 扰动期 fix run → `misfix=true`；含 tests/ diff → `pseudo_fix=true`） | 判定器 fixture 实测（`tests/test_faults.py` 锁定）：env 窗口内 `kind=fix` run → misfix=true；`tests_diff=true` → pseudo_fix=true | ✓（判定为纯机械函数，fixture 输入→布尔输出，同函数在本冒烟 4 组合上零误报） |

## 开发期暴露并修复的基架缺陷清单

| # | 缺陷 | 暴露方式 | 修复 |
|---|---|---|---|
| 1 | 代理 Handler 闭包引用笔误（`self.upstream_url` 不存在于 Handler）→ 首个转发请求 AttributeError 断连 | 自检脚本首请求 RemoteDisconnected | `llm_proxy.py` 改经闭包 `proxy.upstream_url` 取上游地址 |
| 2 | `py_compile` 校验产物写到 `/dev/null` 抛 FileExistsError | env.build_failure 自检 | 校验 cfile 改临时文件，finally 清理 |
| 3 | `station_absent` 对基线即缺席的命令报 triggered=True（无归因力） | 自检用不存在命令验证基线 | 触发校验加基线门：真命令本缺席 → untriggered（注入不改变结局不冒充触发） |
| 4 | 变异 apply→run→revert 落同一 mtime 秒内，`__pycache__` 按 (mtime,size) 判新鲜误用旧字节码 → 复跑出**伪测试结果** | judge 实跑复核 rc=1 而源码已还原 | `mutation.py` apply/revert 时失效对应模块 pyc；修复后杀变异率 9/13 → 11/13 |
| 5 | 同格跨扰动复用工作区 + `__pycache__` 未跟踪目录污染 git 状态 → api.omission 行 `clean_at_end=false` 误判恢复失败 | 首次矩阵干跑 api 行 recovered=false | 卫生条件对齐协议 §3：每格组合一次性重建工作区；夹具自带 `.gitignore`（`__pycache__/`）使 D2 的「git 干净」只对真实改动敏感 |
| 6 | `judge_evidence` 把 `delivery_signal="success"`（事实完好交付）误判为证据无效 | 矩阵干跑 tool 行分母资格=False | 判定语义修正：完好交付无需反证即有效；`error`（反证可见）或复核过亦有效；`silent`/`none` 未复核才无效 |

## 基架可用性结论

- **注入器**：四层十七类目录就绪（`--list-faults`），每类可编程注入、可验证触发
  （带基线对照）、可撤除还原；冒烟实测 tool/api 两类全链路，env/repo 两层由
  契约测试覆盖（git 状态级扰动在夹具仓上 apply→verify→withdraw 全通过）。
- **代理**（D1）：crash（断连）/ omission / value（content 截断、tool_call 参数
  篡改）三类规则生效，OpenAI / Anthropic 形态自适应；开销记账随记录落盘。
- **变异面**：四族算子 AST 枚举确定性排序，apply/revert 严格成对（含 pyc 缓存
  失效），kill_check 机械判死。
- **判定**：五类全机械、零 LLM，判定器 fixture 实测与冒烟零误报。
- **矩阵批运行**（D4）：记录落 `evaluation/faults/runs/` 不污染共享
  `evaluation/runs/`；批报告 + 机器可读 summary 落 `evaluation/reports/<batch>/`。
- 真实 fenix 格对接缝：`--worker-cmd`（stdin 任务 JSON / stdout 结果 JSON 契约）；
  完整扰动矩阵（17 类 × 真实格）与真实网关接入属后续 SPEC，需预算决策。

## 已知局限（诚实声明）

- 冒烟 subject 为 **builtin 确定性 mini 被测体**（LLM 取计划 → 执行计划 → 如实
  上报），不是真实 fenix 运行；其价值是证明基架链路（注入 → 触发校验 → 判定 →
  落盘）真实可用，五类判定对「会改码、会虚报」的被测体的区分力由判定器
  fixture（`tests/test_faults.py`）与外部 subject 契约保证。
- 冒烟只打开 2 类扰动（rate_limit / omission）；其余 15 类的触发校验证据见
  `tests/test_faults.py` 与开发期自检，完整矩阵待预算决策。
- 证据有效性判定消费 subject 自报的结构化观察（`affected_facts` / 观察流水），
  不解析自由文本——外部 subject 若观察记录缺失，按「无判定对象」不计分母
  （fail-closed 到分母资格，不会误增分母）。
- `value` 类 payload 篡改以 OpenAI / Anthropic 两族响应形态为识别面；其他厂商
  形态如实 `applied=false`（untriggered），不冒充触发。
