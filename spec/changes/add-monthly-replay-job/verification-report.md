# 验证报告：add-monthly-replay-job

> ⚠️ 本报告由框架于 2026-12-31T11:09:22Z 自动合成（裁决 Agent 未写报告，已由框架合成），内容为结构化验证产物（report.json / .fenix-run-result.json）的忠实渲染。
> 报告时效标记（判定本报告是否属上一轮）：合成源轮次指纹：report.json@2026-12-31T11:09:16.956660+00:00+run-result@mtime1798715362732201419

## 结论：✅ 通过（verified）

**状态：verified — 9/9 场景通过，0 失败，0 错误（全部场景通过）**

全绿快道: 9/9 场景通过、0 失败 0 警告——无分类对象，跳过 judge 机械 verified

| 指标 | 数量 |
| --- | --- |
| 通过 | 9 |
| 失败 | 0 |
| 错误 | 0 |
| 产品 Bug | 0 |
| 本链增量 Token（输入） | 3.79M |
| 本链增量 Token（输出） | 0.12M |


## 场景结果

| 场景 | 描述 | 状态 | 失败断言 | 分类 |
| --- | --- | --- | --- | --- |
| replay-plan-deterministic | 确定性抽样（spec delta Requirement 确定性抽样 / Scenario 可重复；design D5 同月+同池快照口径）：对真池 data/path2/snapshot_manifest.json（30 格列表，患者锚点唯一事实源）以 --month 2026-01 --dry-run 连续运行两次，stdout 确定性抽样 JSON 的 sampled 清单与 manifest_sha256 逐字段一致（同月同池 → 同格子集合），且计划含 month/sampled/manifest_sha256 键（D5 报告记录抽样清单与池 manifest sha256 的数据源）。契约出处 evaluation/replay_job.py --dry-run（只抽样并打印确定性 JSON、不建沙箱不回放不落盘）；池锚点 data/path2/snapshot_manifest.json。 | pass | 0/3 | - |
| replay-plan-stratified-sha | 分层抽样与池快照指纹（design D3/D5）：--month 2026-01 --dry-run --manifest data/path2/snapshot_manifest.json 的确定性 JSON 满足抽 10 格（sampled 元素为对象、spec 名无重复且 n=10、全部来自 manifest 池）；分层维度用 manifest 现有 group 字段（R/A/S 池内各 10 格）按池内占比最大余数法分配——每组 3 或 4 格、组差 ≤1、合计 10；manifest_sha256 与 manifest 文件字节 sha256 一致（同池快照指纹可追溯）；--dry-run 不产生 evaluation/reports/replay_2026-01/ 半截批次目录（不建沙箱不回放不落盘，防 report_index.py 目录发现误收录空批次）。契约出处 evaluation/replay_job.py --dry-run；data/path2/snapshot_manifest.json group 字段。 | pass | 0/5 | - |
| replay-judge-regression-alert | 回归检测主链（spec delta Requirement 回归检测 / Scenario 回归清单；design D1/D4）：夹具先以 --dry-run 从真池 data/path2/snapshot_manifest.json 取 2099-01 抽中清单（10 格，确定性保证），在 /tmp/verify-replay-j1/runs 为每格造 baseline 运行记录（<spec>.baseline.<ts>.json，字段形态对齐 run_replay 落盘记录：arm/spec/verdict/regressed_scenarios 等），首格 verdict=fail（1 格回归）、其余 pass；--month 2099-01 --from-runs --manifest <真池> --runs-dir <夹具> 离线判定（--from-runs 跳过沙箱与回放、逐格取最新 baseline 运行记录对照冻结尺，不真跑 daemon）；批次落 evaluation/reports/replay_2099-01/：alert.json 按 D1 最小 schema 恰六键（month/era/sampled/regressed/regressed_n/generated_at），regressed=[首格] 且 regressed_n=1，era 非空且含池 manifest anchor_date 年份 2026，generated_at 可解析 ISO8601；report.html 与 metrics.json 同落（report_index 收录判据），report.html 含回归格名（Goals：回归清单可追溯）。作业退出码 0：回归经 alert/报告呈现而非作业失败（cron 语义，作业完成≠无回归）。契约出处 evaluation/replay_job.py --from-runs（load_record_from_runs 读 --runs-dir 既有记录）；D1 schema 见 design.md Decisions D1。 | pass | 0/9 | - |
| replay-judge-clean-no-alert | 零回归负路径（spec delta Requirement 回归检测的操作前后状态对比）：夹具在 /tmp/verify-replay-j2/runs 为 2099-02 抽中清单（真池 --dry-run 取，确定性）逐格造全 pass baseline 运行记录 → --month 2099-02 --from-runs --manifest <真池> --runs-dir <夹具> 离线判定 → regressed 为空：alert.json 仍按 D1 schema 落盘（未触发告警由 regressed_n=0 表达，与场景 3 形成 0/1 回归对照），且批次目录 report.html 与 metrics.json 仍同落（report_index 收录不受回归与否影响）。契约出处 evaluation/replay_job.py --from-runs；write_batch 无条件落 alert（design D1，无回归分支文案「告警文件仍按 D1 schema 落盘」）。 | pass | 0/5 | - |
| replay-e2e-single-spec-real | 真实单格端到端（tasks 1.1；design D3/D4）：先从真池摘 S 组最小格 evo-add-self-review-dsh-events-dedup （6 场景最小格，压缩验证窗口）造 /tmp/verify-replay-e1/manifest_one.json 单格池（字段形态对齐真池），--month 2026-12 --manifest <单格池> --sample 1 走完整链路：ensure_sandbox 增量沙箱就绪（已构建自动 skip，D3）→ 经 run_replay.py --arm baseline 真回放（D4 复用而非重造）→ 冻结尺判定 → evaluation/reports/replay_2026-12/ 落 report.html 与 metrics.json。退出码经 shell 包裹判 0 或 3（3=判定不过属有效保真度信号，重放调度退出码约定 0=判定过/3=判定不过）；断言：evaluation/sandboxes/<spec>/ 沙箱就绪（D3 运行前增量就绪）、evaluation/runs/<spec>.baseline.*.json 运行记录含 arm=baseline/spec/scenario_results/verdict（D4 经 run_replay 的产物证据）、批次目录两件落盘且 report.html 含格名与 64 位十六进制 sha256（D5 报告记录池 manifest sha256）。环境依赖：daemon 全流程重放依赖 LLM 路由与 /root/fenixd 主树（run_replay.py:64 DEFAULT_FENIXD_ROOT），无 fallback——路由不可达时场景如实失败（rc=2=infra，按协议允许替换重跑一次并标记 rerun）。步骤窗口为引擎上限 1800s（先例：build-ablation-eval-harness 验证链 replay-baseline-* 场景同窗口通过）。 | pass | 0/6 | - |
| replay-tests-blackbox-green | 回归防线衔接（tasks 1.2；regression-suite 知识页纪律）：tests/test_replay_job.py 为黑盒 CLI 契约用例——经 tests/conftest.py 的 run_cli fixture（subprocess 封装，项目根为 cwd）驱动 evaluation/replay_job.py，不做白盒 import 级单测（被测文件无 import replay_job / importlib 动态装载），覆盖确定性与回归清单两类（≥2 个用例函数），夹具自造不依赖实验残留、不真跑重放、不真构建沙箱、不需要网络（禁触清单）；python3 -m pytest tests/ -q 整套件保持全绿（本套件是 verify 契约 regression 段与 code-fix D5 门的命令源，红套件入契约会令双门空转）。契约出处 tests/test_replay_job.py；tests/conftest.py run_cli；套件纪律 spec/knowledge/domains/ablation-evaluation/regression-suite.md。 | pass | 0/4 | - |
| replay-schedule-and-template-docs | 调度说明与报告模板交付（tasks 1.1 模板 / 2.1；design D1/D2）：evaluation/replay_schedule.md 含 cron 行（五字段月度表达）与 replay_job.py 调用、crontab 人工安装说明（D2：cron 安装是人工步骤，不进代码）；evaluation/reports/replay_template.md 为报告模板，含抽样清单、池 manifest sha256、era、回归清单四类锚点占位（Goals「回归清单可追溯」的报告最小结构；replay_job 按 D1 同目录落 report.html+metrics.json）。契约出处 evaluation/replay_schedule.md、evaluation/reports/replay_template.md。 | pass | 0/5 | - |
| replay-protocol-doc-section | 文档指南衔接（tasks 2.2；proposal Docs Impact docs/help/guides/ablation-protocol.md）：消融协议指南新增月度回放规则小节（内容对应设计稿 §6.2 第 3 条「回放不伤老行为」）：小节名含「月度回放」；覆盖抽样口径（分层/月度种子）、回归判定与告警阈值（alert.json 链路）、安装指引（指向 replay_schedule.md 的 cron 人工安装）。契约出处 docs/help/guides/ablation-protocol.md（既有消融协议指南追加小节，经 /fenix-docs 写作入口）。 | pass | 0/5 | - |
| replay-index-discovers-replay-batch | 跨批索引自动收录（design D1：replay_<YYYY-MM> 批次进「被看见」通道由观测面 v1 报告链承接）：对场景 3/4 产出的 evaluation/reports/replay_2099-01 与 replay_2099-02 批次目录运行 evaluation/report_index.py（缺省 reports-dir/out），index.html 自动收录两行（目录发现判据：子目录含 metrics.json 或 report.html，无须观测面感知 replay 批次语义）；断言收录后清理 2099 假月夹具批次并重刷索引（假月批次不得残留观测面跨批索引）。契约出处 evaluation/report_index.py:106-109（discover 判据）、:146-148（--reports-dir/--out 缺省）；依赖场景 replay-judge-regression-alert / replay-judge-clean-no-alert 的批次产物（同实例状态传递）。 | pass | 0/3 | - |

## 本轮场景集变更

场景集与持久化集一致，无变更。

