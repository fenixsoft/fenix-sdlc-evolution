# 冒烟验证报告：build-ablation-eval-harness

> 执行时间：2026-12-04（本 SPEC T5.1）。冒烟目标 = 证明消融评测基架端到端可用：
> 沙箱构建器 → 重放调度器 / SWE-bench 执行器 → 判定器 → 运行记录落盘全链路真实运行。
>
> **判定口径（design.md §冒烟验证范围）**：重放判定不过**不视为基架失败**——那本身是
> 有效信号（重放保真度数据）。基架失败的定义 = 运行记录缺失 / 判定器无法产出结果 /
> 沙箱构建不完整。本报告 4 格均非基架失败（4/4 运行记录产出、4/4 判定器产出结果）。

## 冒烟矩阵（4 格 × baseline 臂）

| 格 | Path | 任务 | 组/仓库 | 沙箱构建 | daemon/agent 驱动 | 判定 | token | wallclock |
|---|---|---|---|---|---|---|---|---|
| 1 | Path 2 重放 | `evo-align-codefix-skip-reason-enum` | S 组 | ✓ built | ✓ 实现者派发 82 轮（首轮窗口被 admin 抢占，修复后重跑推进至 implementing） | fail（未达验证段，570s 窗口收口） | in=1,500,811 / out=34,202 | 573.6s |
| 2 | Path 2 重放 | `fix-provider-transient-backoff` | R 组 | ✓ built | ✓ 实现者派发（收口时已核查 27 个任务格） | fail（未达验证段，570s 窗口收口） | 收口快照无锚点（Retry 回写后预算豁免重置） | 575.5s |
| 3 | Path 1 SWE-bench | `django__django-15863` | django/django | ✓ worktree@37c5b8c | ✓ pip 装配 ok + claude 实现（rc=0，135.9s） | fail：F2P `test_inputs` failed；P2P 2 passed/6 failed/1 unmatched | tokens 无回传通道（null） | 390.5s（rerun） |
| 4 | Path 1 SWE-bench | `sympy__sympy-23950` | sympy/sympy | ✓ worktree@88664e6 | ✓ pip 装配 ok + claude 实现（rc=0，187.7s） | fail：F2P `test_as_set` failed；P2P 4/4 passed（零回归） | tokens 无回传通道（null） | 196.5s（rerun） |

运行记录（`evaluation/runs/`）：
- `evo-align-codefix-skip-reason-enum.baseline.20261204T092114Z.json`（+ rejudge）
- `fix-provider-transient-backoff.baseline.20261204T093052Z.json`（+ rejudge）
- `django__django-15863.baseline.20261204T095337Z.json`
- `sympy__sympy-23950.baseline.20261204T095701Z.json`

Path 1 判定明细（官方判定语义逐条核对）：
- **django 格**：F2P 1 条未转通过（`test_inputs` → failed）→ verdict=fail ✓；P2P 出现回归
  （`test_floatformat01` 等 6 条 failed）→ `p2p_no_regress=false` ✓；`#15789`（官方数据集
  内的非测试名杂项条目）→ `unmatched` 剔除不参与判定（与官方 log 解析器同口径）✓。
  verbatim 映射样例：`test_inputs (template_tests.filter_tests.test_floatformat.FunctionTests)`
  → pytest 行 `tests/template_tests/filter_tests/test_floatformat.py::FunctionTests::test_inputs`。
- **sympy 格**：F2P `test_as_set` → failed → verdict=fail ✓；P2P 4/4 passed（零回归）✓。

## 判定一致性核对

1. **Path 1（外部尺）**：判定语义与 SWE-bench 官方一致——「F2P 全过且 P2P 零回归才
   verdict=pass」在 django/sympy 两格实测成立：django 格 F2P 未过 + P2P 回归 → fail；
   sympy 格 F2P 未过 + P2P 零回归 → fail（F2P 单独否决）。
2. **Path 2（冻结尺）**：判定器独立单测通过——
   - 冻结尺解析：三代归档渲染格式（v2-run-stream-modal 20 场景 3 列表头、
     evo-align 10 场景 5 列表头、fix-provider 16 场景 5 列表头）全部解析成功；
   - 判定逻辑：合成报告三分支（冻结 pass 回退→fail、全保持→pass、重放报告缺失→fail）
     单测通过；
   - re-judge 链路：对既有运行记录独立复跑判定器（只读沙箱产物 + 归档尺）产出修正
     记录（framework-error → fail）。
3. **重放侧冻结 pass 集保持核对**：本轮冒烟窗口（570s，工具上限约束）内两格重放均
   未达验证段（无 pass 格产出），场景级一致性核对留待完整消融轮（每格预算 ≥3600s）
   执行——运行记录与判定器接口已就绪，此为预算约束的如实记录，非基架缺口。

## 暴露并修复的基架缺陷清单

| # | 缺陷 | 暴露方式 | 修复 |
|---|---|---|---|
| 1 | 沙箱 config 复制主树后带出 admin 周期任务（code-review/self-review 在沙箱 daemon 里周期派发，抢占重放窗口：首跑格 1 时 9 分钟窗口内 admin 跑了完整一轮 code-review run，实现者仅获 82 轮即被收口） | 格 1 首跑 daemon 日志 | `build_sandboxes.py` 沙箱卫生覆盖：统一关闭 `admin.enabled`/`code_review`/`code_review_fix`/`self_review`（非臂语义，臂覆盖仍由 cfg 臂负责） |
| 2 | force 重建时 `git worktree add` 撞主仓注册残留（prune 后短窗内注册仍可见）间歇失败 | 格 1 重建（失败 2 次后成功） | `build_sandboxes.py` 失败补 prune + 重试一次 |
| 3 | 冻结尺解析器只认 3 列表头（`场景|状态|失败断言`），渲染器 5 列演进（`场景|描述|状态|失败断言|分类`）后两格判 framework-error | 格 1/2 判定 reason | `run_replay.py` 状态列索引从表头行动态探测；新增 `--rejudge` 子命令（判定器独立复跑）；两格 rejudge 修正为 fail |
| 4 | Django 仓测试缺 `DJANGO_SETTINGS_MODULE` → pytest 全 ERROR | 格 3 首跑全 unmatched | `run_swebench.py` 检出 `tests/test_sqlite.py` 时注入 `DJANGO_SETTINGS_MODULE=tests.test_sqlite` |
| 5 | pytest `-q` 吞掉 `-v` 逐行状态行（只剩无后缀摘要行），解析器匹配不到 | 格 3 首跑全 unmatched | 判定命令去 `-q`；解析器兼容「行尾状态」与「行首状态摘要」双形态 |
| 6 | `checkout_base` 对已存在沙箱未清理（rerun 撞路径） | 格 3 rerun | rerun 语义 = 删除重建（保证从 base 出发） |

## 基架可用性结论

- 沙箱构建器：场景 1/2 验收通过（30 沙箱级构建 6s、幂等 skipped、--force/--validate 可用）。
- 重放调度器：场景 3/4 链路验收通过（--list-arms 6 臂、--check-arm patch 幂等校验、
  daemon 驱动至实现中段、运行记录字段完整含 arm/spec/patient_commit/config_sha256/
  model_routing/tokens/rounds/wallclock/scenario_results/verdict）。
- SWE-bench 执行器：场景 5 端到端验收通过（检出→装配→实现→官方判定语义→结果 JSON，
  两格 4/4 判定明细与官方语义一致）。
- 度量聚合器与统计工具：场景 6/7 验收通过（空目录报错、P0 字段齐全、bootstrap 幂等）。
- 完整消融矩阵（6 臂 × 60 任务）不在本 SPEC 范围（后续 SPEC，需预算决策）；每格
  建议预算 ≥3600s（本冒烟 570s 窗口为工具上限约束，重放未达验证段即窗口不足的
  直接证据）。
