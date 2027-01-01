# 验证报告：run-meta-eval-sensitivity-batch

> ⚠️ 本报告由框架于 2027-01-01T00:13:39Z 自动合成（裁决 Agent 未写报告，已由框架合成），内容为结构化验证产物（report.json / .fenix-run-result.json）的忠实渲染。
> 报告时效标记（判定本报告是否属上一轮）：合成源轮次指纹：report.json@2027-01-01T00:11:38.658398+00:00+run-result@mtime1798762414087306134

## 结论：❌ 未通过（Bug Found）

**状态：bug-found — 9/12 场景通过，3 失败，0 错误（3 个真实产品 Bug）**

本轮 12 场景：9 pass、3 fail（上一轮修复的 4 个 test-defect 场景重验全部转绿）。3 个失败逐一归因（classification/evidence/assertion_triage 已逐场景落盘 report.json，归因摘要已更新 judge_attribution.json）：均为 product-bug(minor) 且与上一轮判定一致、本轮复现同值，故按既有归因直接汇入 bug-found 清单——preregister-structure（preregister.yaml prompt_cosmetic/log_format 两臂 predictions 无 min_effect 键，task 2.1 每臂最小效应契约未落实）、arm-probe-mechanism-disabled（arm_probe.json 同两臂 mechanism_disabled=null 且 failure_reason=null，log_format 生效标记未被在体证据证实，违反探针记录契约）、report-preregister-table（report.md §3 七臂清单每臂 8 格即「…」截断，全文 P1 格名 12/30<20，每格 verdict 可判定标记未逐格落实）。三处根因分属三个交付物文件、修复动作互不替代，按聚合规则各报 1 个 Bug；两特异性臂契约元数据缺口（前两处）可合并一次修复链处理。失败均为确定性文件内容检查，无 flaky/env 因素；本轮无场景文件改动，不申报 scenario-repaired。

| 指标 | 数量 |
| --- | --- |
| 通过 | 9 |
| 失败 | 3 |
| 错误 | 0 |
| 产品 Bug | 3 |
| 本链增量 Token（输入） | 4.93M |
| 本链增量 Token（输出） | 0.14M |


## 真实产品 Bug

### BUG-01（severity=minor）· json_output

- 关联场景：preregister-structure
- 描述：preregister.yaml 特异性臂缺最小效应预注册：prompt_cosmetic/log_format 两臂 predictions 的 6 个指标条目均仅含 direction（none）与 note，无任何 min_effect/最小效应键，违反 task 2.1「preregister.yaml 覆盖全 7 臂，每臂含预期方向、目标指标与最小效应」；同文件灵敏度臂（weak_oracle_planner 等）同结构带 min_effect=0.02/0.05，缺键为交付缺口而非检查口径问题
- 根因：生成 preregister.yaml 时将 direction=none 的特异性臂视为无需登记最小效应，未按 task 2.1 的每臂全量契约补键
- 证据（场景 preregister-structure 结构化证据，引用）：
  - failed_assertions: [{"type": "json_output", "selector": "pre.no_effect", "expected": 0, "actual": 2}]
  - screenshots: []
  - first_failed_step: 步骤1(pre): 递归扫描 preregister.yaml 七臂，registered=7、no_direction=0、no_effect=2、no_metric=0，no_effect 命中 prompt_cosmetic/log_format

### BUG-02（severity=minor）· json_output

- 关联场景：arm-probe-mechanism-disabled
- 描述：arm_probe.json 特异性臂生效性记录半空：prompt_cosmetic/log_format 顶层 mechanism_disabled=null（非布尔 true）且 failure_reason=null，既未断言布尔也未给明确失败原因；log_format 的 evidence.in_vivo.log_first_json_key=null、specificity_marker_present=false，该臂生效标记未被任何在体证据证实，违反 spec「臂生效性」+ task 3.1「每臂 mechanism_disabled: true 或附明确失败原因」
- 根因：探针记录生成对特异性臂留 null 兜底，未按探针记录契约二选一（布尔断言或失败原因）落值
- 证据（场景 arm-probe-mechanism-disabled 结构化证据，引用）：
  - failed_assertions: [{"type": "json_output", "selector": "probe.no_reason_when_not_disabled", "expected": 0, "actual": 2}]
  - screenshots: []
  - first_failed_step: 步骤1(probe): arm_probe.json 七臂全覆盖（arms_covered=7、missing=0），但 no_reason_when_not_disabled=2

### BUG-03（severity=minor）· json_output

- 关联场景：report-preregister-table
- 描述：meta_eval_p0_report.md §3 七臂格清单被「…」截断：每臂仅列 8 格即省略（如 wo_blocked_env_gate「不可判定/缺 17 格」仅列 8 个 missing），全文可核 P1 格名并集仅 12/30，低于场景要求的 ≥20，SPEC「报告」的「标记每格 verdict 是否可判定」未逐格落实
- 根因：报告生成时对每臂格清单按固定条数截断加省略号，逐格 verdict 清单被摘要化
- 证据（场景 report-preregister-table 结构化证据，引用）：
  - failed_assertions: [{"type": "json_output", "selector": "report.cells_ok", "expected": true, "actual": false}]
  - screenshots: []
  - first_failed_step: 步骤1(report): missing_arms=0、has_ci/has_direction/has_decidability 全真，但 cells_ok=false（p1_cells_used=12<20）


## 场景结果

| 场景 | 描述 | 状态 | 失败断言 | 分类 |
| --- | --- | --- | --- | --- |
| patches-present | task 1.1：5 个新 patch（3 坏变体 wo_blocked_env_gate / weak_oracle_planner / wo_completion_gate + 2 特异性 prompt_cosmetic / log_format）已落位 evaluation/arms/ 且为合法 diff | pass | 0/11 | - |
| patch-idempotency-recheck | task 1.2：5 个新 patch 在钉扎检出 fenixd-eval-pinned @ da737dd95 临时 worktree 上独立复核「未应用正向 check → 应用 → 已应用反向 check → 还原 → 再正向」全 PASS，且 sha256 已登记 meta_eval_arms.yaml 头注释（临时 worktree 落 /tmp，finally 清理，不动患者树与主树） | pass | 0/8 | - |
| meta-eval-arms-registry | task 1.3：meta_eval_arms.yaml 为可解析 YAML 且登记全 7 臂（5 新 patch 臂 + 复用 wo_verify_engine / wo_attribution），头注释声明边界约定（复用臂权威定义与幂等记录仍在 evaluation/arms/arms.yaml） | pass | 0/7 | - |
| preregister-structure | task 2.1：preregister.yaml 覆盖全 7 臂，每臂含预期方向、目标指标与最小效应（键名容忍中英文变体，递归匹配嵌套结构） | failed（已修正） | 1/5 | product-bug |
| preregister-precedes-runs | task 2.2 + spec「预注册先于运行」：预注册提交时间早于任一 meta-eval 运行记录的 recorded_at（按全引用 git 历史核查——框架收编/合并会把交付物文件重提交，预注册提交可能不在 HEAD 祖先内），并校验 HEAD 与冻结版内容零 diff；且不存在 7 臂之外的幽灵臂记录 | pass | 0/4 | - |
| arm-probe-mechanism-disabled | spec「臂生效性」+ task 3.1 探针：evaluation/reports/meta_eval_p0/arm_probe.json 覆盖 7 臂，每臂 mechanism_disabled: true 或附明确失败原因 | failed（已修正） | 1/4 | product-bug |
| baseline-reuse-p1 | task 3.1 baseline 同格复用：meta 批次不产生任何新 baseline 运行记录，P1 baseline 的 30 格记录原样在册，且 metrics/report 以路径或散文形态标注 P1 baseline 数据来源 | pass | 0/4 | - |
| runner-sampling-anchored | task 3.1：run_meta_eval.py 落位可编译，抽样域锚定 P1 baseline（源码引用 evaluation/reports/p1_baseline 与 plan.resolved，消费 meta_eval_arms.yaml），输入 plan.resolved.json 为 30 格完整（R/A/S 各 10） | pass | 0/6 | - |
| metrics-json-ci-structure | task 3.2 + spec「报告字段」：meta_eval_p0_metrics.json 覆盖 7 臂，每臂指标含 Δ（差值）与 95% CI 结构（配对 bootstrap 口径；预注册 insufficient_pairs 档——配对格数<2——按规则如实输出 null 容忍） | pass | 0/5 | - |
| report-preregister-table | task 3.2/4.2 + spec「报告」：meta_eval_p0_report.md 含 7 臂 × 指标的 Δ 与 95% CI、预注册方向 × 实测对照与可判定性标记，且所列被测格全部落在 P1 baseline 30 格域内、不少于 20 格 | failed（已修正） | 1/6 | product-bug |
| tests-meta-eval-green | task 5.1：tests/test_meta_eval.py 全绿（pytest 输出 passed）；patch 幂等校验脚本 check_patch_idempotency.py 带 __main__ 可独立运行且被测试套件包裹；报告字段校验覆盖 meta_eval_p0/arm_probe | pass | 0/4 | - |
| docs-meta-eval-section | task 5.2：docs/help/guides/ablation-protocol.md 新增 meta-evaluation 章节（现文档 0 处 meta-eval / 0 处 特异性，据此判新增），灵敏度/特异性检验规则入册 | pass | 0/4 | - |


## 断言级豁免清单

以下失败断言被归类为非产品缺陷（不记产品 Bug），逐条列出供人工复核豁免是否掩盖真实缺陷（场景级一句话归因不足以复核）。

无非 product-bug 的被豁免失败断言。

## 本轮场景集变更

当前稳定场景集共 12 个（第 1 轮）。

- 首轮写入 12 个场景

