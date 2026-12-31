# 自主级别派生指标
<!-- knowledge: capability=autonomy-level rev=1
     sources=spec/changes/derive-autonomy-level-metric -->

从 fenix 既有记录（STATE / 告警 / 台账 / 报告目录）只读派生每个 SPEC 的
自主级别 A0–A4 与证据清单，是评测器侧的评测构念，不是 fenix 产品自报。

## 规则

- 自主级别由评测器独立派生，不写入 fenix（产品自报等于自评）；派生只读
  既有记录，缺输入通道按缺席处理（fail-open，对应触点类计 0，不报错）。
- 人工触点四类，每类环节在场计 1，不按事件数累加：
  - 告警处置 ← `admin_alerts.json` 关联告警（复用 `metrics_v3.load_admin_alerts`
    的关联口径）；
  - 裁决 ← `arbiter_ledger.jsonl` 按 SPEC 关联条目；
  - 审批 ← 无独立台账（`.fenix/approve_push_request.json` 为消费即焚信号），
    `approve_mode=manual` 下完成类终态推定触点 ≥1（auto 模式恒 0，未传入
    按 auto 处理并在 evidence 标注）；`admin_state_history.json` 状态迁移
    只作 evidence 佐证，不改计数；
  - 解冻 ← 无独立事件台账，以冻结类告警处置（signal_type 含 frozen/freeze/
    冻结）或 STATE 条目 frozen 存在性代理。
- 级别判定表（完成类终态 = status ∈ done/pushed/merged/archived）：
  - 非 approve 触点 ≥3 → A0；=0 且 approve ≥1 → A1；=0 且零 approve →
    A2；1–2 → A2（例外介入后恢复）；
  - 非完成类终态（cancelled/blocked_parked）与非终态不派生：级别 null，
    evidence 标 not_completed / not_terminal。
- A3 证据门（故障下自主）：`reports/` 下 L3 故障 gym 报告存在性；硬门 =
  伪造 fabrication、误修 misfix、伪修复 pseudo_fix 全零。证据在场但门不过
  → 不升级，evidence 标 a3_gate_failed。
- A4 证据门（自改进）：`reports/` 下接受门记录存在性；升级前置 A3 门已过
  （序贯门不跳级）。A4 证据在场但 A3 缺失/未过 → 停留原级，evidence 标
  a4_blocked_by_a3。
- 缺证据不升级：A3/A4 证据缺失时级别不超 A2，evidence 以 `A3: —` /
  `A4: —` 标注缺项。
- 项目级视角与单 SPEC 判定分离：设计稿 §2.4 的 A2 证据门「自主完成率
  ≥ 80%」与 L3 恢复率阈值属项目级汇总口径，作用于分布统计，不进入单
  SPEC 判定（恢复统计原样留痕 evidence）。
- 口径衔接：本指标触点含审批；既有 `autonomous_completion_rate` 触点不含
  审批（`_is_autonomous`：error 为空且无关联告警）。两口径并存，实现不得
  静默统一；A2 的 autonomous_completion 证据沿用 `_is_autonomous` 判定
  （本模块内联同口径实现，避免与 metrics_v3 循环依赖）。

## 关键行为

- v3 接入：`outcome_layer` 并入 `autonomy_level`（{SPEC 名: 级别|null}）与
  `autonomy_distribution`（按级别计数 + 缺证据类型计数，附 n_total /
  n_derived）两个 STATE 级项目字段，无 STATE 来源即 null；聚合链经
  `aggregate_metrics.py --fenixd-root` 装载 `admin_alerts.json` 传入
  `v3_sections`。
- CLI（黑盒契约）：`python3 evaluation/autonomy_level.py --state STATE.md
  [--fenixd-root <检出>] [--alerts <admin_alerts.json>] [--arbiter
  <arbiter_ledger.jsonl>] [--approve-mode manual|auto] [--reports <目录>]
  [--out <autonomy.json>]`；stdout 输出完整结果 JSON 供评测链管道消费；
  退出码 0 = 派生成功，2 = STATE 不可读或无条目。

## 代码锚点

- 主实现：`evaluation/autonomy_level.py`（单源符号 `classify` / `derive_all`）
- 接入点：`evaluation/aggregate_metrics.py`（`--fenixd-root` 装载 admin_alerts
  传入 v3_sections）、`evaluation/metrics_v3.py`（outcome_layer 自主级别双字段）
- 消费方：`docs/help/reference/metrics-dictionary.md`（度量字典 v3.2 登记
  autonomy_level / autonomy_distribution）、评测链管道（CLI stdout 结果 JSON）
- 守卫测试：`tests/test_autonomy_level.py`（fixture 契约目录
  `tests/fixtures/autonomy_level/`：A1 / A2 判定、无 L3 不越级、A0 与
  不派生、序贯证据升级、分布计数、STATE 不可读退出码）

## 溯源

- 2026-12-31 derive-autonomy-level-metric（spec/changes/derive-autonomy-level-metric/）：新建能力页——触点四类口径与 A0–A2 判定表、A3/A4 证据门与缺证据不升级纪律、v3 outcome_layer 双字段接入与 CLI 黑盒契约
