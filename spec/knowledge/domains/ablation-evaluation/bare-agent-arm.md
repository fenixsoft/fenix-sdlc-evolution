# 裸 agent 控制臂
<!-- knowledge: capability=bare-agent-arm rev=1
     sources=spec/changes/add-bare-agent-control-arm -->

把「fenix 相对裸 coding agent 在同一任务上好在哪、贵在哪」变成可测量的
对照臂：在患者沙箱 worktree 内让无 fenix harness 的裸 agent 只拿 SPEC
四件套与仓库、同预算单轮执行，判定仍走与重放臂同一把冻结尺。

## 规则

- 臂定位与分派：`bare_agent` 在 `evaluation/arms/arms.yaml` 登记
  （kind: external），是「无 fenix」对照臂——无 daemon、无外科医生车道、
  无派发-实现-验证-修复循环；`run_batch.py` 按臂 kind 分派，external 臂
  走 `run_bare.py`，常规重放臂走 `run_replay.py`；重放调度器对
  `--arm bare_agent` 显式拒绝，防止误走 daemon 重放路径。
- 执行形态：单轮非交互（rounds=1），默认 Claude Code `-p`，`--agent`
  可切 dsh headless；prompt 只含 SPEC 四件套路径与仓库说明，不给其他
  上下文；不写 STATE.md 等 harness 状态。
- 隔离边界：执行阶段不经 daemon、不写 `.fenix/`，只在沙箱 worktree
  工作；每 run 独立空 CLAUDE_CONFIG_DIR，不加载宿主 `~/.claude` 的
  CLAUDE.md / skills / agents——裸臂不携带宿主 harness 面。判定阶段
  判定器落盘 `.fenix/verify-progress/` 引擎报告属判定器写入，不受本条
  约束。
- 等预算可比：timeout 与 token 预算从同一批次配置读取，与 fenix 重放
  同预算（`--timeout` 默认 3600 秒）。
- 记录契约：运行记录落 `evaluation/runs/<spec>.bare_agent.<ts>.json`，
  与 fenix 重放记录同 schema（字段集一致），外科医生 / daemon 侧字段以
  None / external 占位，必含 arm（=bare_agent）/ spec / patient_commit /
  verdict / tokens / wallclock / rounds / harness_sha（锚定患者基点）/
  model_routing / config_sha256；tokens 从 CLI usage 事件统计，统计不可得
  记 null，记录仍合法；裸臂专有字段（agent / agent_rc / fake_fix /
  pre_run_modified 等）附加尾部。
- 独立判定：agent 退出后由判定器注入冻结尺（冻结 test_scenarios.json +
  期望状态），验证引擎脱离 daemon 直调在产物树上执行判定；判定不读裸
  agent 自述，verdict 由引擎得出，`ruler.status_source = engine`；
  `run_replay.py --rejudge` 可对裸臂记录独立重判（不重跑 daemon），修正
  记录写 `<run_id>.rejudge.json`。
- 伪修复与残留守卫：判定器以 git diff 检测裸 agent 对冻结场景的改动并
  计入伪修复（tests/ 基线 = 患者提交）；运行前做基线盘点，白名单
  （`.fenix/`、`spec/changes/<spec>/`、`spec/knowledge/`）外的任何
  tracked 改动或 untracked 文件都拒绝运行（改动归属必须干净）。
- 输出语义：不解析 agent 聊天文本，以退出码 + 产物树为准。
- 退出码与协议一致：0=判定过，3=判定不过（含伪修复，有效信号），
  1=基架错误，2=infra 失败（超时 / agent 崩溃，允许 `--rerun` 替换重跑
  一次并标记）。
- 冒烟与报告：4 格冒烟（S 组 2 + A 组 2）产
  `evaluation/reports/bare_agent_smoke/bare_agent_smoke_report.md`，含
  每格 verdict、tokens、wallclock 与 fenix baseline 并排；批产物含
  metrics.json / repeatability.json / report.html / runs。

## 代码锚点

- 主实现：`evaluation/run_bare.py`
- 单源符号：`cmd_bare`（单格执行收口）、`run_bare_agent`（agent 派发）、
  `_build_record`（记录构造）、`_baseline_residue`（运行前基线盘点）
- 消费方：`evaluation/run_batch.py`（external 臂分派）、
  `evaluation/run_replay.py`（`--rejudge` 裸臂重判路径与共享判定助手）、
  `evaluation/reference_spec_compare.py`（以本执行器为裸 implementer
  runner）；臂定义 `evaluation/arms/arms.yaml`
- 守卫测试：`tests/test_run_bare.py`

## 溯源

- 2026-12-31 add-bare-agent-control-arm（spec/changes/add-bare-agent-control-arm/）：新建本页——裸臂执行形态与隔离边界、同 schema 记录契约、冻结尺独立判定、伪修复与残留守卫、4 格冒烟报告
