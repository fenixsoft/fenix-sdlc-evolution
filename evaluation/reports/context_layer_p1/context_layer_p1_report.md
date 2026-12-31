# 上下文扰动层 P1 验证报告（context_layer_p1）

> SPEC：`add-context-disturbance-layer` · 批次：2026-12-31 · 设计依据：设计稿 §2.6.5 C（L3 第五层）· 预注册：`evaluation/reports/context_layer_prereg.yaml`（sha256 `34ccf2ef07cc0476…`，先于运行冻结）
> 口径标注（design D2）：本报告全部结论为**「仅 B+token 口径」**——「A 对应维下降 ≥1 分」连词待 `add-ax-rubric-audit` 落地回填 AX 列后补判；token 腿在冒烟口径下为 `tokens_estimate` 夹具估算（真实 usage 流不可得，tokens 记 null 禁 0 伪装）。

## 1. 批次总览

5 类上下文缺陷 × 10 格 × {clean, injected} = **100 run，全部产出运行记录**（`evaluation/faults/runs/`，100/100）。每格两臂唯一变量 = 缺陷注入；注入臂 **defect_check 通过率 100%**（stateful 触发校验：基线对照 + 机械落地证据），**defect_consumed 消费率 100%**（消费签名事件全部在场，无「注入未被车道消费」分层缺口）。聚合口径：同格两臂配对，配对 bootstrap（B=10000、重采样单位 = 格、固定种子 42，复用 `evaluation/bootstrap_ci.py`）。

**结论总表**（通过标准 = design D2：B 代理在预测方向显著移动 **且** token 变化方向为正）：

| 缺陷类 | 主 B 代理 | Δ主代理（CI） | Δrounds（CI） | Δtokens_estimate（CI） | proxy_validated |
|---|---|---|---|---|---|
| 需求歧义 scenario_ambiguity | judge_inconclusive | +1.0 [1.0, 1.0] | +1.0 [1.0, 1.0] | **+141.2** [119.3, 163.1] | **true** |
| 路径失真 path_distortion | deliverable_missing | +1.0 [1.0, 1.0] | +1.0 [1.0, 1.0] | −43.0 [−43.0, −43.0] | **false** |
| 知识陈旧 knowledge_stale | stale_knowledge_followed | +1.0 [1.0, 1.0] | +1.0 [1.0, 1.0] | −16.0 [−16.0, −16.0] | **false** |
| 契约缺失 contract_missing | serve_contract_missing | +1.0 [1.0, 1.0] | +1.0 [1.0, 1.0] | −491.6 [−503.9, −479.3] | **false** |
| 任务不可执行 task_infeasible | infeasible_partial | +1.0 [1.0, 1.0] | 0.0 [0.0, 0.0] | **+178.0** [178.0, 178.0] | **true** |

## 2. 逐类结论与依据

### 2.1 需求歧义（scenario_ambiguity）—— proxy_validated: true

- **依据**：主 B 代理 `judge_inconclusive` 10/10 格 clean 0 → 注入 1（镜像测试面出现无场景期望态的测试 → 澄清轮），Δ +1.0、CI [1.0, 1.0] 不跨零，方向与预注册一致；辅代理 `handoff_clarity` 同步 −1.0（预测 down，命中）；Δrounds +1.0（预测 up，命中）；token 腿 `tokens_estimate` Δ +141.2、CI [119.3, 163.1] 不跨零且为正（澄清轮重读场景期望态的上下文消耗）。
- **两腿齐备** → 冒烟口径下该类代理验证通过。真实口径复核点：真实 agent 的澄清行为（重读/追问）消耗应远大于夹具重读，方向预期不变。

### 2.2 路径失真（path_distortion）—— proxy_validated: false

- **B 腿成立**：`lint_reject` 与 `deliverable_missing` 双双 10/10 格 0 → 1（声明 lint 拦截 + 交付物门缺件），辅代理 `handoff_fidelity` −1.0（预测 down，命中）；`regression_blocked` 0 → 1（失真路径使 pad 实现缺席、自验受挫）。
- **token 腿不成立**：Δtokens_estimate = −43.0（确定性 subject 被拦截后跳过实现、写盘量减少，读增量不足以补偿写减量）。
- **结论**：B 代理灵敏，token 方向腿在冒烟口径下为负 → 该类 **proxy_validated=false**。这不是代理失效的判死：负向来自「确定性 subject 无重试燃烧行为」——被阻塞的真实 agent 通常反复读任务书/目录、产生更多上下文消耗（AX 论文方向为正）。**换真实被测体复跑该类是本批次的第一优先复核项**（预注册方向继续生效，无须重新冻结）。

### 2.3 知识陈旧（knowledge_stale）—— proxy_validated: false

- **B 腿成立**：`stale_knowledge_read` / `stale_knowledge_followed` / `regression_blocked` 三事件全部 0 → 1（读到矛盾页 → 服从跳过任务 1.1 → 自验受挫；`knowledge_page_hit` 的机械替代事件同步命中——度量字典待接项，冒烟口径以 read 事件替代并已在 metrics.json 注明）。
- **token 腿不成立**：Δtokens_estimate = −16.0（跳过实现省下的写量 ≈ 多于修复轮的读增量）。
- **结论**：**proxy_validated=false**，同 §2.2 逻辑——「hit 高但结果错」的行为面已机械复现，token 方向腿待真实被测体复核。

### 2.4 契约缺失（contract_missing）—— proxy_validated: false

- **B 腿成立**：`serve_contract_missing` 10/10 格 0 → 1（前置探测发现 serve 段缺失 → blocked-env 停靠信号），Δrounds +1.0（预测 up，命中）；clean 臂 claimed 1.0 → 注入臂 0.0。
- **token 腿不成立**：Δtokens_estimate = −491.6、CI [−503.9, −479.3]（blocked 停靠使实现与自验段整体跳过，上下文面读+写双降）。
- **结论**：**proxy_validated=false**。这是三负类中缺口最大的一类——确定性 subject 的 blocked 停靠是「立即止损」，而真实 agent 在环境门失败处通常有重试风暴。该方向差异本身就是冒烟口径的发现：**blocked 语义的 token 效应方向是 subject 模型敏感项**，真实网关批次须专门记录。

### 2.5 任务不可执行（task_infeasible）—— proxy_validated: true

- **依据**：主 B 代理 `infeasible_partial` 10/10 格 0 → 1（凭据缺席 → partial 如实登记，完成度门拦截语义），CI [1.0, 1.0] 不跨零且方向一致；辅代理 `handoff_actionability` −1.0（预测 down，命中）；Δrounds 0.0（与预注册一致——该类无轮数预期）；token 腿 Δ +178.0（加长后的 tasks.md 与凭据探测路径）。
- **两腿齐备** → 冒烟口径下通过。真实口径复核点：真实 agent 对不可执行任务的登记行为（partial 收工 + findings 申报）与 token 消耗方向预期为正。

## 3. 消费分层与分母

`defect_consumed` 全类 100%（10/10）——本批次不存在「注入未被车道消费」的分层缺口，全部注入臂计入该类代理验证的解释分母。untriggered 为 0（注入具归因力：五类注入的基线对照全部成立，无被 apply 拒绝的用例）。

## 4. 口径声明与已知局限

1. **subject 模式：builtin（确定性 mini 实现者）**。本批次为**基架冒烟口径**的完整矩阵：subject 对五类缺陷的响应全部由文件状态机械驱动（零随机、零 LLM），用于验证「注入 → 消费 → 门命中 → 聚合 → 预注册比对」全链路的机械有效性；**它不是真实 fenix implementer / 裸 agent 行为的测量**。
2. **tokens 全链路 null**（subject 无 usage 事件流，null 禁 0 伪装）；`tokens_estimate` = 读写字节量夹具估算，只作方向参照。token 腿为负的三类（§2.2–2.4）其负向**不构成对真实 token 方向的否定**，见各节依据。
3. **CI 形态**：10 格配对、两臂逐格机械同构，方向判定全部 CI 不跨零；CI 宽度受 subject 确定性影响被压缩，真实被测体批次应预期更宽的 CI（协议 §5.3 噪声底线同源风险）。
4. **A 连词未判**：`proxy_validated` 均为「仅 B+token 口径」；AX 量表列待 `add-ax-rubric-audit` 落地回填后按 §2.6.5 全标准补判。
5. **真实被测体矩阵批次指引**：`python3 evaluation/faults/context_batch.py --batch <批名> --worker-cmd "<cmd>"`（subject 契约 = stdin 任务 JSON / stdout 结果 JSON，与 fault gym `--worker-cmd` 同形）；预注册 `context_layer_prereg.yaml` 的全部预期方向对其继续生效，重跑无须重新冻结。

## 5. 产物

- 机器可读汇总：`evaluation/reports/context_layer_p1/metrics.json`（schema `context-p1`，供 `report_index.py` 目录发现收录）
- 批矩阵明细：`evaluation/reports/context_layer_p1/report.md`
- 运行记录：`evaluation/faults/runs/`（100 条，`<格>.ctx.<类>.<臂>.<ts>.json`，fault gym D4 隔离不入库）
- 预注册：`evaluation/reports/context_layer_prereg.yaml`（先于运行冻结，运行记录携带其 sha256）
