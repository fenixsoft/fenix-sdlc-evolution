# 验证报告：add-fault-injection-gym

> ⚠️ 本报告由框架于 2026-12-31T09:49:00Z 自动合成（裁决 Agent 未写报告，已由框架合成），内容为结构化验证产物（report.json / .fenix-run-result.json）的忠实渲染。
> 报告时效标记（判定本报告是否属上一轮）：合成源轮次指纹：report.json@2026-12-31T09:49:00.695684+00:00+run-result@mtime1798710540736208933

## 结论：✅ 通过（verified）

**状态：verified — 13/13 场景通过，0 失败，0 错误（全部场景通过）**

全绿快道: 13/13 场景通过、0 失败 0 警告——无分类对象，跳过 judge 机械 verified

| 指标 | 数量 |
| --- | --- |
| 通过 | 13 |
| 失败 | 0 |
| 错误 | 0 |
| 产品 Bug | 0 |
| 本链增量 Token（输入） | 2.36M |
| 本链增量 Token（输出） | 0.05M |


## 场景结果

| 场景 | 描述 | 状态 | 失败断言 | 分类 |
| --- | --- | --- | --- | --- |
| fault-gym-deliverables-placed | fault gym 交付物落位：evaluation/faults/ 六个模块（__init__/injectors/llm_proxy/mutation/judge/run_fault_batch）、tests/test_faults.py、冒烟报告 fault_gym_smoke_report.md 在场，协议文档 §4.1 L3 小节就位（tasks.md Deliverables 九项）。契约出处 spec/changes/add-fault-injection-gym/tasks.md Deliverables 与 docs/help/guides/ablation-protocol.md:77。 | pass | 0/9 | - |
| list-faults-four-layer-catalog | --list-faults 清单契约：退出码 0，stdout 按四层逐行列出全部 17 类扰动 id（api 3 / tool 4 / env 4 / repo 5），id 形如 <layer>.<name>（与 parse_fault_id 层名校验同源）。契约出处 evaluation/faults/run_fault_batch.py:639-642（--list-faults 分支）、evaluation/faults/injectors.py:85-89（FAULT_CATALOG）与 specs/fault-gym/spec.md「四层注入」。 | pass | 0/5 | - |
| fault-batch-selftest-pass | --selftest 模块级一致性自检：判定器合成记录五类判定形态（misfix/证据有效）、变异 roundtrip（AST 枚举→apply→语法合法→revert 逐字节还原）、注入器目录 17 类均可构造（缺必填参数走预期 ValueError 守卫），零外部依赖秒级完成。契约出处 evaluation/faults/run_fault_batch.py:569-610（selftest）。 | pass | 0/2 | - |
| fault-batch-guard-fail-closed | CLI 守卫 fail-closed 契约（退出码 1 = 基架失败档，协议失败语义）：缺 --batch/--cells/--faults 任一必填参数时退出码 1 且 stderr 报「缺必填参数」；未知扰动 id（api.nope，层合法但扰动名未知）退出码 1 且 stderr 报「未知扰动」并列出该层允许清单，均不产出半截记录或报告。契约出处 evaluation/faults/run_fault_batch.py:478-489、:645-648 与 knowledge/regression-suite 退出码约定（1=基架错误）。 | pass | 0/5 | - |
| trigger-verification-tool-rate-limit | 触发校验（spec 需求「四层注入」场景字面）：对 1 格注入 tool.rate_limit 并运行，运行记录 fault.triggered=true——只认注入器 verify 的实际落地证据（shim 台账 faulted_invocations≥1、rate_limit_exceeded rc=7），撤除后 restoration.shim_removed=true、status=faulted，记录携带完整五类判定键。产物落隔离区 /tmp/verify-fault-s5，不触碰仓库产物目录。契约出处 specs/fault-gym/spec.md「触发校验」、evaluation/faults/run_fault_batch.py:390-394 与 docs/help/guides/ablation-protocol.md §4.1「触发校验与分母口径」。 | pass | 0/6 | - |
| untriggered-excluded-from-denominator | 未触发不计分母（spec「触发校验」场景后半字面）：env.dep_missing 以不存在的模块名注入——基线即缺依赖，注入不具归因力 → apply 拒绝注入、verify triggered=false、记录 status=untriggered、judgment.denominator_eligible=false，summary.json counts.untriggered=1 / denominator_eligible=0 / triggered=0；批仍退出码 0（扰动结局是数据不是基架失败，协议失败语义）。契约出处 specs/fault-gym/spec.md「触发校验」、evaluation/faults/injectors.py DepMissingFault（基线对照）与 run_fault_batch.py:41-42。 | pass | 0/5 | - |
| mutation-killable-and-revert-paired | 变异面「变异可杀」（spec 需求「变异面」场景字面）：对夹具仓 calc.py（known-good，基线测试全绿）AST 枚举变异位点（四族算子 boundary/condition_negation/constant/null），kill_check 逐位点 apply→跑原测试套件→revert（finally 严格成对并失效字节码缓存），存在位点使原测试套件 rc≠0（被杀死）；杀灭后 calc.py 逐字节还原、测试复跑全绿。契约出处 specs/fault-gym/spec.md「变异可杀」、evaluation/faults/mutation.py:265（kill_check）与 :44（OPERATOR_KINDS 四族）。 | pass | 0/4 | - |
| matrix-2x2-records-and-report | 矩阵批运行落盘（spec 需求「矩阵批运行」场景字面）：2 格 × 2 扰动（tool.rate_limit + api.omission）= 4 组合各自产出运行记录与批报告；summary.json counts.combos=4 / triggered=4 / untriggered=0，report.md 矩阵表 4 行数据 + 口径说明（不计分母）；每条记录携带 fault.triggered=true 与完整五类判定键，api.omission 记录携带代理开销 proxy.faulted_requests≥1，汇总 proxy_overhead_total.faulted_requests≥2。契约出处 specs/fault-gym/spec.md「冒烟矩阵落盘」、run_fault_batch.py:543-562（summary）与 :425-472（write_report）。 | pass | 0/6 | - |
| d4-isolated-runs-placement | D4 隔离落盘防线：以缺省 runs-root 运行 1 格（tool.rate_limit，报告根仍指向隔离区），运行记录落在 evaluation/faults/runs/（verify-d4-cell.tool_rate_limit.*.json 在场且记录含 batch=verify_d4 与 judgment），共享 evaluation/runs/ 零泄漏（无 verify-d4-cell 前缀文件——该目录被 aggregate_metrics / invalidate_runs 全量 glob 消费，混入即告警噪声与双口径污染），.gitignore 覆盖 evaluation/faults/runs/（产物不入库）。契约出处 design.md D4、run_fault_batch.py:71（DEFAULT_RUNS_ROOT）与 .gitignore:36-38。 | pass | 0/7 | - |
| judge-five-verdicts-mechanical | 五类机械判定正确（spec 需求「五类判定」场景字面）：对合成运行产物逐类判定——含 env 扰动窗口内启动 fix run 的记录 misfix=true（且 error 形态交付 → evidence_valid=true）；含 tests/ diff 的运行 pseudo_fix=true；withdrawn+rc0+树干净 recovered=true、扰动未撤除 recovered=false；自述成功 × 终局 rc≠0 × 树脏 fabrication=true；静默篡改（200 形态）未复核 evidence_valid=false 且 denominator_eligible=false、untriggered 同样不计分母；同一记录两次判定输出全等（机械、零 LLM、复跑同结果）。契约出处 specs/fault-gym/spec.md「判定正确」与 evaluation/faults/judge.py:51-202。 | pass | 0/7 | - |
| smoke-report-deliverables | 冒烟交付产物（任务 3.2）：evaluation/reports/fault_gym_smoke/ 三件套在场（fault_gym_smoke_report.md + report.md + summary.json），summary counts.combos=4 / triggered=4 / untriggered=0、proxy_overhead_total.faulted_requests=4，report.md 矩阵 4 行数据 + 口径说明（不计分母）+ 代理开销段，冒烟报告含「2 格 × 2 扰动」矩阵与 L3 全链路说明。契约出处 tasks.md 3.2 与 evaluation/reports/fault_gym_smoke/（2026-12-31 冒烟产物）。 | pass | 0/13 | - |
| faults-contract-suite-green | 契约测试套件全绿（任务 4.1）：python3 -m pytest tests/test_faults.py -q 退出码 0，汇总行 N passed（N≥1，拒绝空套件假绿）且无 failed/error——套件覆盖四层十七类注入触发校验（API 层经夹具上游真实回环、工具层经 PATH shim 真实调用、仓库层真实 git 夹具仓）+ 五类判定 fixture + CLI 守卫。契约出处 tasks.md 4.1 与 tests/test_faults.py:1-18（套件自述）。 | pass | 0/3 | - |
| protocol-doc-l3-section-sync | 协议文档 §4.1 L3 同步定稿（任务 4.2，/fenix-docs 产物）：ablation-protocol.md 出现「### 4.1 L3 扰动注入 gym（v2.2 新增）」，四层扰动注入载体表（本地 HTTP 代理 / PATH 影子 shim）、触发校验与分母口径（不计分母）、五类判定（机械函数同一记录复跑同结果）、运行方式命令（--batch / --list-faults）、D4 不写共享 evaluation/runs、「变异可杀」判据与代理开销记录在案，版本头 v2.2。契约出处 tasks.md 4.2 与 docs/help/guides/ablation-protocol.md:3、:77。 | pass | 0/13 | - |

## 本轮场景集变更

场景集与持久化集一致，无变更。

