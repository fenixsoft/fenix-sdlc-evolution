# 验证报告：build-ablation-eval-harness

> ⚠️ 本报告由框架于 2026-12-04T12:41:07Z 自动合成（裁决 Agent 未写报告，已由框架合成），内容为结构化验证产物（report.json / .fenix-run-result.json）的忠实渲染。
> 报告时效标记（判定本报告是否属上一轮）：合成源轮次指纹：report.json@2026-12-04T12:39:46.927739+00:00+run-result@mtime1796388062856495353

## 结论：❌ 未通过（Bug Found）

**状态：bug-found — 18/19 场景通过，1 失败，0 错误（1 个真实产品 Bug）**

19 场景全部实跑：18 pass、1 fail。唯一失败 aggregate-malformed-record-tolerated 为 product-bug（major）：aggregate_metrics.py load_runs 缺必填字段校验，坏记录被静默计入 metrics（total_runs 虚增、unknown 幽灵臂、无 stderr 警告），违反其 docstring 与 tasks.md 4.1 的『跳过+警告』契约；确定性缺陷，源码行引用即证，免复现。其余 18 场景含 4 重放/2 SWE-bench 冒烟格、构建/臂/异常路径/文档核验全过。

| 指标 | 数量 |
| --- | --- |
| 通过 | 18 |
| 失败 | 1 |
| 错误 | 0 |
| 产品 Bug | 1 |
| 本链增量 Token（输入） | 5.39M |
| 本链增量 Token（输出） | 0.14M |


## 真实产品 Bug

### BUG-01（severity=major）· output_match

- 关联场景：aggregate-malformed-record-tolerated
- 描述：aggregate_metrics.py 坏记录容错契约未实现：缺必填字段的坏记录被静默计入 total_runs 并落 unknown 臂，既不跳过也无 stderr 警告，污染 P0 度量的运行清单与臂分布
- 根因：load_runs（evaluation/aggregate_metrics.py:47-54）仅校验 JSON 可解析且为 dict，未按模块 docstring 第30行『字段缺失/非法时跳过并 stderr 警告』承诺校验必填字段；缺字段记录一路流入 spec_level（arm 缺失落 unknown，第74行）与 period 汇总 total_runs
- 证据（场景 aggregate-malformed-record-tolerated 结构化证据，引用）：
  - failed_assertions: [{"type": "output_match", "selector": "regex 警告关键词（warn/skip/跳过/缺失/broken 等）", "expected": "stderr 含坏记录跳过警告", "actual": "组合输出无任何警告关键词：{\"out\": \"/tmp/tmp.sd5GhZHpkj/out.json\", \"total_runs\": 2, \"arms\": [\"swe-baseline\", \"unknown\"]}——坏记录被计入 total_runs=2 并落 unknown 臂，证明未跳过"}]
  - screenshots: []
  - first_failed_step: 步骤1(tolerant): 聚合器对缺必填字段坏记录 {"broken":...} 静默放行——无 stderr 警告且计入运行清单（tasks.md 4.1 要求跳过+警告）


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
| replay-baseline-s-align-codefix | 重放冒烟格 1（S 组 baseline）：--arm baseline --spec evo-align-codefix-skip-reason-enum --timeout 1200（场景文件缺陷修复：执行器自超时须落在引擎窗口 1800s 内，原 3600s 超预算必被强杀且零证据），退出码 0 或 3（3=判定不过属有效保真度信号）；2=执行器自超时（design.md 卫生条件 1 infra 语义；此时运行记录已落盘、契约断言照常核验，步骤仅在该记录存在时放行）；运行记录含 arm/spec/patient_commit/scenario_results/verdict/tokens/wallclock/config_sha256 全字段，patient_commit=患者锚点 e252e6b0，config_sha256 与沙箱 config.yaml 实际 sha256 一致。环境依赖：fenixd daemon 全流程重放依赖 LLM 路由，无 fallback——路由不可达时场景如实失败（退出码 2=infra 按协议可替换重跑一次，design.md 卫生条件 1）。步骤窗口为引擎上限 1800s。（出处: specs.md 场景 4） | pass | 0/11 | - |
| replay-baseline-r-fix-provider | 重放冒烟格 2（R 组 baseline）：对 fix-provider-transient-backoff 跑 baseline 重放（--timeout 1200，场景文件缺陷修复：执行器自超时须落在引擎窗口 1800s 内，原 3600s 超预算必被强杀且零证据），退出码 0 或 3；2=执行器自超时（卫生条件 1 infra 语义，运行记录已落盘且契约断言照常核验，步骤仅在该记录存在时放行）；运行记录字段完整且 patient_commit=患者锚点 49482854。环境依赖：LLM 路由，无 fallback（同重放冒烟格 1）。步骤窗口 1800s。（出处: tasks.md 5.1） | pass | 0/9 | - |
| swebench-sympy-23950 | SWE-bench 冒烟格 1：--instance sympy__sympy-23950 --timeout 900 --keep-sandbox（场景文件缺陷修复：impl 段执行器自超时须落在引擎窗口 1800s 内，原 3600s 超预算必被强杀且零证据；impl 自超时→rc=2 如实 infra 失败并留 setup.log/impl_agent.out 证据），退出码 0 或 3；结果 JSON 含 instance_id/fail_to_pass_result/pass_to_pass_result/verdict/tokens/wallclock/setup_commit 全字段，setup_commit=selected30.json 的 environment_setup_commit c6cb7c56，verdict 与 F2P/P2P 记录自洽（pass⇒F2P 全过且 P2P 零回归；fail⇒至少一条 F2P 未过）；沙箱 setup.log 存在。环境依赖：PyPI 网络装配 + fenix-new 流程 LLM 路由，无 fallback——不可达时如实失败，由框架按环境问题升级处置。步骤窗口 1800s。（出处: specs.md 场景 5；tasks.md 3.1/5.1；data/path1/selected30.json） | pass | 0/11 | - |
| swebench-django-15863 | SWE-bench 冒烟格 2：--instance django__django-15863 --timeout 900 --keep-sandbox（场景文件缺陷修复：impl 段执行器自超时须落在引擎窗口 1800s 内，原 3600s 超预算必被强杀且零证据），断言同 sympy 格：字段完整、setup_commit=0fbdb978、verdict 自洽、setup.log 留痕。环境依赖：PyPI 网络 + LLM 路由，无 fallback。步骤窗口 1800s。（出处: tasks.md 3.1/5.1；data/path1/selected30.json） | pass | 0/11 | - |
| swebench-unknown-instance-rejected | 异常路径：--instance 传入不存在的实例 id，执行器必须在环境装配前显式失败（退出码非 0），不产生运行记录。（出处: tasks.md 3.1） | pass | 0/2 | - |
| aggregate-metrics-p0-fields | 度量聚合器 P0 输出：runs/ 已有运行记录时 --runs evaluation/runs --out evaluation/metrics.json 退出码 0；metrics.json 递归含 SPEC 级 P0 字段（first_pass_rate/rework_loop_tokens/attribution_dist/breaker_rate）与运行清单计数字段。（出处: specs.md 场景 6 前半；tasks.md 4.1） | pass | 0/5 | - |
| aggregate-empty-runs-dir-rejected | 异常路径：对空 runs 目录聚合必须退出码非 0 且输出明确错误，不产出静默空指标。（出处: specs.md 场景 6 后半；tasks.md 4.1） | pass | 0/3 | - |
| aggregate-malformed-record-tolerated | 坏记录容错：runs 目录混入一条缺字段坏记录（连同一条好记录），聚合器跳过坏记录并 stderr 警告、整体退出码 0 且产出 metrics JSON，不得因单条坏记录崩溃。（出处: tasks.md 4.1） | failed（已修正） | 1/3 | product-bug |
| bootstrap-demo-deterministic | bootstrap 统计工具自校验：--demo 输出配对 bootstrap（B=10000）均值差点估计与 95% CI；同一输入连续两次运行输出逐字节一致（固定种子）；文件头注释含预注册判定规则（fast-track 降级）与 B=10000。（出处: specs.md 场景 7；tasks.md 4.2） | pass | 0/5 | - |
| smoke-report-four-cells | 冒烟报告入库核验：evaluation/smoke_report.md 存在，含 4 个冒烟格（2 重放 + 2 SWE-bench）各自成败/判定/token/wallclock、判定一致性核对与基架缺陷清单；evaluation/runs/ 下 ≥4 条运行记录佐证。（出处: specs.md 场景 8；tasks.md 5.1；依赖 4 个冒烟运行场景） | pass | 0/9 | - |
| readme-docs-finalized | README 与双文档定稿核验：evaluation/README.md 含 5 模块表、退出码约定与消融臂表；docs/help/guides/ablation-protocol.md 含臂/bootstrap CI 协议内容；docs/help/reference/metrics-dictionary.md 含 4 个 P0 字段字典条目。（出处: tasks.md 5.2；proposal.md Modified Capabilities） | pass | 0/7 | - |


## 断言级豁免清单

以下失败断言被归类为非产品缺陷（不记产品 Bug），逐条列出供人工复核豁免是否掩盖真实缺陷（场景级一句话归因不足以复核）。

无非 product-bug 的被豁免失败断言。

## 本轮场景集变更

场景集与持久化集一致，无变更。

