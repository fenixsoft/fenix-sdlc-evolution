# 金丝雀集与发布门
<!-- knowledge: capability=canary-release-gate rev=1
     sources=spec/changes/add-canary-release-gate -->

L4 私有金丝雀是「同分布抽出后移出开发可见范围」的最后一段尺：20–30 格
（缺省 24）私有格只在发布门运行，开发可见的评测批次与进化过程不得触碰；
候选 harness 提交要过金丝雀 / replay / L0 三路输入的 fail-closed 机械门。

## 规则

- 三源合池抽样：L1 取 `data/path2/snapshot_manifest.json` 组标签、L2A 取
  `data/l2a/l2a_manifest.json` 任务族、L2B 取
  `data/l2b/l2b_manifest.json` 卡族；分层维度是来源 × 族/组，最大余数法
  按池内占比分配格数；层内以季度种子
  `sha256("<季度>|<池 manifest sha256>|<id>")` 十六进制排名取前 k，同季度
  重复采样成员集一致（确定性口径与月度回放同款）。
- ID/哈希防火墙：`evaluation/canary/set.json` 入库，但成员只含 ID、来源、
  层标签、`content_sha256`（锚定池条目/任务包/卡目录内容，供漂移检测）
  与轮换标记元数据；任务内容不进集合，池内容本体留在各池 manifest。
- 跨源 ID 冲突与池不足建集拒绝（rc=1）；重建既有 set.json 须显式
  `--force`，不静默重抽；`rotate` 的 `--force` 允许同季度幂等重选。
- 季度轮换：`rotate --quarter` 每季轮出 ceil(active/3)（1/3），名额按层
  分配（防全局排名偏斜单层）后层内种子排名选出；轮出者标记 `released`
  （`released_quarter` + `release_reason=rotate`）并入可见池，可复用进开发
  可见评测批次；同层从池补位，集合规模不变、各族比例 ±1 格；层内候选不足
  时余量从其余层补齐并留痕。
- 显式轮出：`release --ids <id,...>` 用于泄漏或人工处置，`--reason` 记
  原因、`--refill` 同层补位维持规模；已 released 成员重复标记幂等，不改写
  历史。
- 发布门三路输入，缺任一路即 `gate: fail`，不猜不补：金丝雀（active 成员
  × `--canary-results` 运行结果，目录/文件与 `evaluation/runs/` 同形）为
  必需；replay 是月度回放 `alert.json`（`--replay-alert` 显式路径，缺省
  自动发现 `evaluation/reports/replay_*/alert.json` 最新一份）；L0 是
  SWE-bench 外部锚运行结果（`--l0-results` 显式路径）。
- 翻转带：格级 verdict 一致率 5/6 → 翻转带 1/6，各源回归格数超过
  `max(1, floor(n × 1/6))` 即 fail；单格翻转在任何规模下不单独触发；
  金丝雀 / replay / L0 三源同口径。
- 保持率带：场景保持率组内 SD 0.102 → 连续指标带宽 2σ，金丝雀保持率均值
  跌幅 > 0.204 即 fail；保持率数据缺席为 advisory「—」，不 0 伪装。
- 非有效信号（framework-error / ruler-invalid / ruler-mismatch / infra）
  不计分母、如实单列为覆盖缺口；有效判定覆盖不足集合规模 → 标注
  `insufficient` 并 fail。
- 退出码：门 fail 是有效信号（退出码 3，报告照常落盘）；基架错误（
  set.json/结果文件缺失损坏、参数非法）为退出码 1，且不落门报告。
- 门报告落 `evaluation/reports/gate/<批次>/gate_report.json`，不写共享
  `evaluation/runs/`；schema 由
  `evaluation/reports/release_gate_schema.json` 固定（schema_version=1.0、
  kind=release_gate、12 必填键、additionalProperties=false）；报告强制携带
  本批次最小可检效应（MDE：verdict 面 1 格、保持率面 0.204）。

## 关键行为

- 观测面发布门面板（`report_html.py` v3 区块）：`--gate-report` 显式路径
  优先，缺省自动发现 reports 根下 `gate/*/gate_report.json` 最新一份（
  generated_at 排序、目录名兜底平局）；无门报告或字段缺口显「—」，判定
  徽标 pass/fail，回归行注记列回归格与容许带，零 JS。
- 主干链：三源池分层抽样建集 → 季度 rotate 1/3 维持规模与分层 → 候选
  harness 提交时汇集三路结果 → 噪声带机械判定 → 门报告落盘 → 观测面
  渲染发布门面板。

## 代码锚点

- 主实现：`evaluation/canary.py`（金丝雀集管理 CLI）、
  `evaluation/release_gate.py`（发布门运行器）、
  `evaluation/canary/set.json`（入库集合）
- 单源符号：`pick_stratified`（层内种子排名抽样）、`cmd_sample` /
  `cmd_rotate` / `cmd_release`（三子命令入口）、`allowed_regressions`
  （容许回归带规则）、`evaluate`（门判定）、`load_replay_alert`（replay
  自动发现）
- 消费方：`evaluation/report_html.py`（`load_gate_report` /
  `render_release_gate` 发布门面板与锚点集 `GATE_ANCHORS`）；门报告 schema
  `evaluation/reports/release_gate_schema.json`；协议口径
  `docs/help/guides/ablation-protocol.md` §4.6 / §4.7
- 守卫测试：`tests/test_canary.py`、`tests/test_release_gate.py`（黑盒
  CLI 契约用例）

## 溯源

- 2026-12-31 add-canary-release-gate（spec/changes/add-canary-release-gate/）：新建：三源分层抽样金丝雀集与 ID/哈希防火墙、季度轮换 1/3 与显式 release、发布门三路输入 fail-closed 噪声带判定、门报告落 reports/gate、观测面发布门面板
