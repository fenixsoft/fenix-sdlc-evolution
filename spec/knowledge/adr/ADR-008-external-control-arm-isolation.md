# ADR-008：外部对照臂与 fenix 机制隔离——裸臂执行不经 daemon、不写 .fenix/

date: 2026-12-31
status: accepted

## Context

评测集第一 duty 是回答「fenix 相对裸 coding agent 在同一任务上好在哪、贵在哪」；既有 6 个消融臂全是「fenix 减一机制」，缺「无 fenix」对照（bare_agent，kind: external）。对照效度取决于裸臂的「裸」：执行阶段若接触 daemon、写 `.fenix/`、或携带宿主 harness 面（CLAUDE.md / skills / agents），对照即被污染成「少配置的 fenix」而非「无 fenix」。同时判定又必须复用 fenix 的冻结尺与引擎报告落盘（`.fenix/verify-progress/`），需要明确这些写入的归属，避免与隔离规则自相矛盾。

## Decision

- external 对照臂（bare_agent 及后续同 kind 臂）执行阶段不经 daemon、不写 `.fenix/`，只在患者沙箱 worktree 工作，且不携带宿主 harness 面（每 run 独立空 CLAUDE_CONFIG_DIR）。
- 判定阶段（`--rejudge` 收口）由判定器注入冻结尺并落盘引擎报告，该写入属判定器而非裸 agent，不受隔离约束；冻结尺注入通道与常规重放（Path 2）相同，尺子独立性不因臂而异。
- 重放调度器对 external 臂显式拒绝，批次按臂 kind 分派专属执行器，防止外部臂误走 daemon 重放路径。

## Consequences

- 后续任何新增外部对照臂都必须遵守同一隔离边界：执行不沾 fenix 机制、判定走统一冻结尺通道；让裸臂获得任何 fenix 机制（读 `.fenix/` 状态、加载宿主配置等）都违反本裁定。
- 代价：裸臂执行与判定分属两个阶段、两套写入主体，排障时须按写入归属区分「裸 agent 干的」与「判定器干的」；裸臂 tokens 等自述数据只能从 CLI usage 事件统计，不可得时记 null。
