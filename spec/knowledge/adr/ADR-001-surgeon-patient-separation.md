# ADR-001：消融实验采用外科医生/患者分离架构

date: 2026-12-04
status: accepted

## Context

fenixd 要做机制级消融自证：既要让被测任务回到历史环境（fenixd 归档任务在
其合并父提交上重放、SWE-bench 任务在 base_commit 上执行），又要对当前
框架施加机制开关（关归因、关零 LLM 验证引擎、关回归闸门、关蒸馏、全走
fast-track）。两重需求若在同一棵树上满足，机制补丁会污染患者历史、患者
环境又会反过来限制补丁施加，且任何对 fenixd 主树的写入都直接威胁日常
开发车道的稳定性。同时，判定必须独立于被测系统内部状态，否则机制开关
可以「教会」判定器放水，实验失去意义。

## Decision

执行架构采用外科医生/患者物理分离：

- 患者（patient）= 被测任务环境，独立 git worktree 沙箱（Path 2 = 归档
  合并提交的父提交检出 + 四件套注入 + P 期知识快照回置；Path 1 =
  SWE-bench base_commit + environment_setup_commit 环境），患者树只读。
- 外科医生（surgeon）= 当前框架的只读检出（commit 钉扎进运行清单）+
  消融臂（cfg 覆盖片段合并进沙箱配置，或 git apply 补丁施加于外科医生
  检出副本，双向幂等校验），驱动 daemon 在患者沙箱上完成全流程。
- 判定器只读产物与运行记录，不读外科医生内部状态（与 fenixd judge
  独立性同构）；臂清单唯一事实源为 evaluation/arms/arms.yaml。

## Consequences

- 后续所有消融/重放类 SPEC（完整消融矩阵、黄金标尺套件）都在此架构上
  扩展，不再重新设计执行拓扑。
- fenixd 主树零写入：实验副作用被限制在 evaluation/sandboxes/ 与
  evaluation/runs/（均 gitignore）。
- 一切患者侧改动必须经外科医生车道——患者只读纪律是硬约束，手工改
  患者树即实验作废。
- 代价：每任务一沙箱的磁盘与构建开销；臂补丁须随框架演进持续过
  `git apply` 幂等校验，框架大改时补丁可能失配需重制。
