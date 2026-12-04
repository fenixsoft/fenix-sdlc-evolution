# 验证报告：build-ablation-eval-harness

> ⚠️ 本报告由框架于 2026-12-04T11:07:18Z 自动合成（裁决 Agent 未写报告，已由框架合成），内容为结构化验证产物（report.json / .fenix-run-result.json）的忠实渲染。
> 报告时效标记（判定本报告是否属上一轮）：合成源轮次指纹：report.json@2026-12-04T11:04:13.375291+00:00+run-result@mtime1796382432352163804

## 结论：❌ 未通过（Bug Found）

**状态：bug-found — 10/19 场景通过，1 失败，0 错误（1 个真实产品 Bug）**

19 场景：10 通过、1 失败、8 因依赖传播未执行（blocked-env）。唯一直接失败为 run_replay.py 运行记录 wallclock 字段名契约违例（product-bug，确定性、免复现），其余 8 场景同根因级联未执行，不另立 Bug。修复键名后需重跑验证以解锁下游重放/聚合/SWE-bench/冒烟报告 8 个场景的实际执行。

| 指标 | 数量 |
| --- | --- |
| 通过 | 10 |
| 失败 | 1 |
| 错误 | 0 |
| 产品 Bug | 1 |
| 本链增量 Token（输入） | 2.64M |
| 本链增量 Token（输出） | 0.09M |


## 真实产品 Bug

### BUG-01（severity=major）· json_output

- 关联场景：replay-baseline-s-align-codefix、replay-baseline-r-fix-provider、aggregate-metrics-p0-fields、swebench-sympy-23950、aggregate-empty-runs-dir-rejected、aggregate-malformed-record-tolerated、swebench-django-15863、swebench-unknown-instance-rejected、smoke-report-four-cells
- 描述：run_replay.py 运行记录字段名违反 SPEC 契约：实写 wallclock_s，specs.md 场景4/tasks.md 2.2 约定为 wallclock；该断言失败经 depends_on 级联阻塞其余 8 个下游场景（依赖传播未执行），按聚合规则并报 1 个 Bug
- 根因：evaluation/run_replay.py:449 以 "wallclock_s": wallclock 写入运行记录，与 SPEC 字段契约不一致。修复建议：改键名为 wallclock（或兼容双写 wallclock 与 wallclock_s）；下游 aggregate_metrics.py 仅读 tokens 不受影响，但按 SPEC 取 wallclock 的消费方会取空
- 证据（场景 replay-baseline-s-align-codefix 结构化证据，引用）：
  - failed_assertions: [{"type": "json_output", "selector": "rec_check.fields_ok", "expected": true, "actual": false}]
  - screenshots: []
  - first_failed_step: 步骤2 rec_check：fields_ok=false——运行记录缺 SPEC 约定字段 wallclock；同记录 arm/spec/patient_commit/config_sha256/verdict 五项断言全过，唯一缺失键为 wallclock（实写 wallclock_s）


## 场景结果

| 场景 | 描述 | 状态 | 失败断言 | 分类 |
| --- | --- | --- | --- | --- |
| build-s-two-specs | 患者沙箱定向构建（S 组 2 条）：--group S --only 两条，验证 built:2/failed:0、四件套注入、HEAD 指向 manifest 患者提交、沙箱 config.yaml 存在、knowledge_n>0 条目的 spec/knowledge/ 知识快照回置；两选条目分别覆盖 knowledge_n>0 与 knowledge_n=0 两条知识分支。（出处: specs.md 场景 1；tasks.md 1.1；患者锚点 data/path2/snapshot_manifest.json） | pass | 0/14 | - |
| build-a-group-idempotent | A 组全量构建 + 二次运行幂等：连续两次 --group A，两次退出码均 0，第二次输出 skipped:10（已存在且完整跳过不重建）。（出处: specs.md 场景 2；tasks.md 1.1） | pass | 0/5 | - |
| build-r-group-fix-provider | R 组全量构建：--group R 一次建 10 个患者沙箱（built:10/failed:0），并验证 R 组冒烟对象 fix-provider-transient-backoff 沙箱四件套与 config.yaml 就位。（出处: tasks.md 1.1 --group R；design.md 冒烟范围；患者锚点 49482854） | pass | 0/5 | - |
| build-validate-force-cycle | 沙箱完整性校验正反路径与 --force 重建：删除 add-task-artifact-ownership-gate 沙箱 design.md → --validate 判不完整（退出码非 0）→ --force 重建（built:1）→ --validate 复验通过、design.md 恢复、HEAD 仍指向患者提交 0a021250（回归点）。（出处: tasks.md 1.1 --force/--validate） | pass | 0/9 | - |
| build-unknown-spec-rejected | 异常路径：--only 传入不存在的 spec 名，构建器必须显式失败（退出码非 0 或摘要 failed≥1 附失败原因），且不在 sandboxes/ 留下该名义沙箱目录。（出处: tasks.md 1.1 构建摘要 failed 计数与失败原因） | pass | 0/3 | - |
| list-arms-and-arm-files | 消融臂清单与臂文件交付：--list-arms 输出全部 6 臂且每臂带 config_overrides 或 patch 声明；arms/ 下 5 个臂文件与 arms.yaml 存在，arms.yaml 含双向幂等校验记录（git apply --check 与 reverse）。（出处: specs.md 场景 3 前半；tasks.md 2.1） | pass | 0/17 | - |
| check-arm-wo-attribution-idempotent | patch 型臂幂等校验：对已构建 A 组沙箱 evo-persist-stray-escalation-clock 连续两次 --check-arm wo_attribution，两次退出码均 0（git apply --check 通过且可重复执行）。（出处: specs.md 场景 3 后半） | pass | 0/2 | - |
| replay-unknown-arm-rejected | 异常路径：--arm 传入不存在臂名，重放调度器必须快速显式失败（退出码非 0，1=基架错误语义），不启动重放、不产生运行记录。（出处: tasks.md 2.2 退出码约定） | pass | 0/2 | - |
| replay-baseline-s-align-codefix | 重放冒烟格 1（S 组 baseline）：--arm baseline --spec evo-align-codefix-skip-reason-enum --timeout 3600，退出码 0 或 3（3=判定不过属有效保真度信号）；运行记录含 arm/spec/patient_commit/scenario_results/verdict/tokens/wallclock/config_sha256 全字段，patient_commit=患者锚点 e252e6b0，config_sha256 与沙箱 config.yaml 实际 sha256 一致。环境依赖：fenixd daemon 全流程重放依赖 LLM 路由，无 fallback——路由不可达时场景如实失败（退出码 2=infra 按协议可替换重跑一次，design.md 卫生条件 1）。步骤窗口为引擎上限 1800s。（出处: specs.md 场景 4） | failed（已修正） | 1/11 | product-bug |
| replay-baseline-r-fix-provider | 重放冒烟格 2（R 组 baseline）：对 fix-provider-transient-backoff 跑 baseline 重放，退出码 0 或 3；运行记录字段完整且 patient_commit=患者锚点 49482854。环境依赖：LLM 路由，无 fallback（同重放冒烟格 1）。步骤窗口 1800s。（出处: tasks.md 5.1） | failed（已修正） | - | product-bug |
| aggregate-metrics-p0-fields | 度量聚合器 P0 输出：runs/ 已有运行记录时 --runs evaluation/runs --out evaluation/metrics.json 退出码 0；metrics.json 递归含 SPEC 级 P0 字段（first_pass_rate/rework_loop_tokens/attribution_dist/breaker_rate）与运行清单计数字段。（出处: specs.md 场景 6 前半；tasks.md 4.1） | failed（已修正） | - | product-bug |
| bootstrap-demo-deterministic | bootstrap 统计工具自校验：--demo 输出配对 bootstrap（B=10000）均值差点估计与 95% CI；同一输入连续两次运行输出逐字节一致（固定种子）；文件头注释含预注册判定规则（fast-track 降级）与 B=10000。（出处: specs.md 场景 7；tasks.md 4.2） | pass | 0/5 | - |
| swebench-sympy-23950 | SWE-bench 冒烟格 1：--instance sympy__sympy-23950 --timeout 3600 --keep-sandbox，退出码 0 或 3；结果 JSON 含 instance_id/fail_to_pass_result/pass_to_pass_result/verdict/tokens/wallclock/setup_commit 全字段，setup_commit=selected30.json 的 environment_setup_commit c6cb7c56，verdict 与 F2P/P2P 记录自洽（pass⇒F2P 全过且 P2P 零回归；fail⇒至少一条 F2P 未过）；沙箱 setup.log 存在。环境依赖：PyPI 网络装配 + fenix-new 流程 LLM 路由，无 fallback——不可达时如实失败，由框架按环境问题升级处置。步骤窗口 1800s。（出处: specs.md 场景 5；tasks.md 3.1/5.1；data/path1/selected30.json） | failed（已修正） | - | product-bug |
| aggregate-empty-runs-dir-rejected | 异常路径：对空 runs 目录聚合必须退出码非 0 且输出明确错误，不产出静默空指标。（出处: specs.md 场景 6 后半；tasks.md 4.1） | failed（已修正） | - | product-bug |
| aggregate-malformed-record-tolerated | 坏记录容错：runs 目录混入一条缺字段坏记录（连同一条好记录），聚合器跳过坏记录并 stderr 警告、整体退出码 0 且产出 metrics JSON，不得因单条坏记录崩溃。（出处: tasks.md 4.1） | failed（已修正） | - | product-bug |
| readme-docs-finalized | README 与双文档定稿核验：evaluation/README.md 含 5 模块表、退出码约定与消融臂表；docs/help/guides/ablation-protocol.md 含臂/bootstrap CI 协议内容；docs/help/reference/metrics-dictionary.md 含 4 个 P0 字段字典条目。（出处: tasks.md 5.2；proposal.md Modified Capabilities） | pass | 0/7 | - |
| swebench-django-15863 | SWE-bench 冒烟格 2：--instance django__django-15863 --timeout 3600 --keep-sandbox，断言同 sympy 格：字段完整、setup_commit=0fbdb978、verdict 自洽、setup.log 留痕。环境依赖：PyPI 网络 + LLM 路由，无 fallback。步骤窗口 1800s。（出处: tasks.md 3.1/5.1；data/path1/selected30.json） | failed（已修正） | - | product-bug |
| swebench-unknown-instance-rejected | 异常路径：--instance 传入不存在的实例 id，执行器必须在环境装配前显式失败（退出码非 0），不产生运行记录。（出处: tasks.md 3.1） | failed（已修正） | - | product-bug |
| smoke-report-four-cells | 冒烟报告入库核验：evaluation/smoke_report.md 存在，含 4 个冒烟格（2 重放 + 2 SWE-bench）各自成败/判定/token/wallclock、判定一致性核对与基架缺陷清单；evaluation/runs/ 下 ≥4 条运行记录佐证。（出处: specs.md 场景 8；tasks.md 5.1；依赖 4 个冒烟运行场景） | failed（已修正） | - | product-bug |


## 断言级豁免清单

以下失败断言被归类为非产品缺陷（不记产品 Bug），逐条列出供人工复核豁免是否掩盖真实缺陷（场景级一句话归因不足以复核）。

无非 product-bug 的被豁免失败断言。

## 本轮场景集变更

当前稳定场景集共 19 个（第 1 轮）。

- 首轮写入 19 个场景

