# 验证报告：add-bare-agent-control-arm

> ⚠️ 本报告由框架于 2026-12-31T10:48:44Z 自动合成（裁决 Agent 未写报告，已由框架合成），内容为结构化验证产物（report.json / .fenix-run-result.json）的忠实渲染。
> 报告时效标记（判定本报告是否属上一轮）：合成源轮次指纹：report.json@2026-12-31T10:48:44.709153+00:00+run-result@mtime1798714124743260948

## 结论：✅ 通过（verified）

**状态：verified — 10/10 场景通过，0 失败，0 错误（全部场景通过）**

全绿快道: 10/10 场景通过、0 失败 0 警告——无分类对象，跳过 judge 机械 verified

| 指标 | 数量 |
| --- | --- |
| 通过 | 10 |
| 失败 | 0 |
| 错误 | 0 |
| 产品 Bug | 0 |
| 本链增量 Token（输入） | 2.27M |
| 本链增量 Token（输出） | 0.04M |


## 场景结果

| 场景 | 描述 | 状态 | 失败断言 | 分类 |
| --- | --- | --- | --- | --- |
| bare-executor-cli-surface | 裸臂执行器 CLI 参数面：--spec/--sandbox/--timeout/--agent {claude,dsh} 均在 help 中声明（出处 evaluation/run_bare.py:459-474，tasks 1.1） | pass | 0/5 | - |
| bare-arm-registered-external | 臂注册：arms.yaml 含 bare_agent 条目且 --list-arms 可见、kind 为 external（出处 evaluation/arms/arms.yaml:100-107，tasks 2.1） | pass | 0/4 | - |
| bare-executor-unknown-spec-fail-closed | 失败语义（基架错误）：--spec 不在 snapshot_manifest 时快速显式失败 rc=1，不启动裸 agent（出处 evaluation/run_bare.py:341-344，tasks 1.3） | pass | 0/2 | - |
| bare-replay-path-rejected | 防误用：--arm bare_agent 不走 daemon 重放路径，显式拒绝 rc=1 并指向专属执行器 run_bare.py（出处 evaluation/run_replay.py:1152-1159） | pass | 0/3 | - |
| bare-executor-mock-contract-suite | 黑盒契约套件：mock agent 下运行记录 schema（arm=bare_agent/rounds=1/harness_sha=患者基点/tokens 输入侧全量/model_routing/ruler.status_source=engine）、退出码 0/3/1/2 全映射、rejudge 消费裸臂记录、run_batch arm_kind 分派查找全链锁定（出处 tests/test_run_bare.py，tasks 1.2/1.3/2.2/3.1/5.1） | pass | 0/3 | - |
| bare-arm-batch-dispatch-dry-run | 批量分派：run_batch.py --dry-run 接受 bare_agent 格并分派到 run_bare（出处 evaluation/run_batch.py:259-264，tasks 2.2） | pass | 0/3 | - |
| bare-arm-rejudge-missing-record | 独立判定错误路径：--rejudge 对不存在的运行记录显式失败 rc=1（出处 evaluation/run_replay.py:1318-1320，tasks 3.1） | pass | 0/2 | - |
| bare-arm-smoke-records-schema | 4 格冒烟真值（S 组 2 + A 组 2）：归档运行记录与 run_replay 同 schema（arm=bare_agent、rounds=1、verdict/tokens/wallclock/rounds/harness_sha/model_routing 字段齐备）；完成引擎重判的记录 status_source=engine，infra 退出记录（verdict=infra_agent_exit，agent rc=1）按设计无重判、ruler=null（run_bare.py:278/409-416）（出处 evaluation/reports/bare_agent_smoke/runs/，tasks 1.2/4.1，spec.md「同 schema」「冻结尺重判」场景） | pass | 0/16 | - |
| bare-agent-smoke-report-table | 冒烟报告存在且含 4 格与 baseline 同格并排对照表（verdict / tokens / wallclock 列，bare_agent 行 4 行）（出处 evaluation/reports/bare_agent_smoke/bare_agent_smoke_report.md，tasks 4.2，spec.md「报告存在」场景） | pass | 0/10 | - |
| bare-arm-docs-registered | 文档同步：README 模块表收 run_bare.py，协议 §2 臂表收 bare_agent（external）条目与判定路径说明（出处 evaluation/README.md:12/137/151、docs/help/guides/ablation-protocol.md:51/53，tasks 5.2） | pass | 0/4 | - |

## 本轮场景集变更

场景集与持久化集一致，无变更。

