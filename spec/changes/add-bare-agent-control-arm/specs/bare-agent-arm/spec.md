## ADDED Requirements

### Requirement: 裸臂执行
`run_bare.py` SHALL 在指定患者沙箱内启动裸 agent，只提供 SPEC 四件套与仓库，产出同 schema 运行记录。

#### Scenario: 同 schema
- **WHEN** 对任一 Path 2 沙箱运行 `--arm bare_agent`
- **THEN** runs/ 下新增 `<spec>.bare_agent.<ts>.json`，含 verdict / tokens / wallclock / rounds / harness_sha / model_routing 字段

### Requirement: 独立判定
裸臂记录 SHALL 由冻结尺独立重判；判定不读取裸 agent 自述。

#### Scenario: 冻结尺重判
- **WHEN** 对裸臂记录运行 `run_replay.py --rejudge`
- **THEN** verdict 由引擎在产物树上执行冻结场景得出，`ruler.status_source = engine`

### Requirement: 冒烟报告
4 格冒烟 SHALL 产出报告，含每格 verdict、tokens、wallclock 与 fenix baseline 并排。

#### Scenario: 报告存在
- **WHEN** 冒烟批次完成
- **THEN** `evaluation/reports/bare_agent_smoke/bare_agent_smoke_report.md` 含 4 行对照表
