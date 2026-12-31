# 基准腐化审计节律
<!-- knowledge: capability=benchmark-audit rev=1
     sources=spec/changes/add-benchmark-audit-cadence -->

评测集是静态资产但会腐化（SWE-bench Pro V2：731 任务中 480 需修复/退役），
本能力每季度一条命令对评测卡池（L2B 绿地卡）做四类机械检查，产出健康
报告并按退役/修复比例给阈值告警，驱动卡池修复与任务摄入退役标记。

## 规则

- **四类检查逐卡机械判定**：
  - `image_buildable` 镜像可构建：卡六件齐全（`load_card` 结构校验）+
    `reference.tar` 安全解包 + `hidden_tests.py` / `nfr_tests.py` 语法
    可编译；卡的「镜像」即参考工作区装配体，装配失败 = 镜像不可构建。
  - `hidden_tests_green` 隐藏测试绿：参考工作区经 NFR 基线握手
    （`L2B_NFR_BASELINE`）采基线后跑 `hidden_tests.py`，SUMMARY
    failed=0 且退出码 0 才算绿——与作者侧验证门槛同语义，检
    「隐藏测试在参考实现上仍全绿」的漂移。
  - `ruler_valid` 尺子有效：`# covers:` 注解覆盖 `card.yaml` req_ids
    全集 + NFR 阈值键在场 + `reference_spec.md`（金标）非空；隐藏测试、
    阈值、金标任一缺件即尺子失效。
  - `solvability` 可解性复验：按比例抽样（缺省 10%，`--sample-ratio`
    可调），经 `--solve-cmd` 派独立 agent 从 `spec.md` 文本解题，隐藏
    测试在派发之后**盲注入**其工作区复跑（agent 工作期间不可见，与路 B
    盲解同纪律）。
- **动作词表**（每卡一个 action，`ingest.py --retire` 退役阶段按同词表
  消费）：`ok` 适用检查全过；`repair` 可修复损坏（结构缺件 / 元数据
  不一致 / 测试语法错 / 隐藏测试在参考上失败 / NFR 基线采集失败 / 尺子
  无效）；`retire` 镜像级损坏（`reference.tar` 解包失败或含不安全成员）；
  `unsolvable` 独立 agent 从文本解题未过隐藏测试。
- **阈值告警**：退役/修复比例 = (repair + retire + unsolvable) / 总卡数
  > 10% → `needs_attention: true`；严格大于，恰好 10% 不告警。
- **抽样跳过语义**：未提供 `--solve-cmd`、比例 ≤ 0、或无静态检查全过的
  合格卡时，可解性复验整段 skipped（如实留痕，不计分母）；只有静态检查
  全过（action=ok）的卡才入抽样池。
- **确定性抽样口径**：`sha256("<seed>|<卡id>")` 十六进制排名取前 n，与
  月度回放、金丝雀同款种子排名口径——同种子 + 同池必抽到同一组卡，
  可重复、可审计。
- **审计与出题门同一把尺**：卡结构与解析语义单源复用
  `evaluation/l2b_validate.py`（`load_card` 结构校验 / `safe_extract_tar`
  防御性解包 / `coverage_of` REQ 覆盖对账 / NFR 基线握手），审计口径与
  作者侧验证门槛零漂移。
- **季度节律**：每季度一次，可与任务摄入管线的季度刷新同步运行；季度
  标签按 UTC 推导（如 2026-Q4），`--quarter` 可覆盖。
- **产物落盘**：`--out-dir`（缺省 `evaluation/reports/benchmark_audit/`，
  相对路径以仓库根锚定）落 `health.json`（schema `benchmark-audit/1`，
  字段面固定于 `evaluation/reports/benchmark_audit_schema.json`，同时是
  `ingest_config.yaml` `retire.audit_report` 的缺省消费路径）与
  `report.md`（按 `benchmark_audit_template.md` 模板填充，残留
  `{{...}}` 占位符视为模板漂移、显式失败，不落半填充报告）。
- **退出码**：0 健康（无退役/修复/不可解条目）/ 3 判定不过（存在
  repair / retire / unsolvable 条目，有效信号非基架失败）/ 1 基架错误
  （池目录缺失、无卡、solve-cmd 模板占位符非法等）。
- **处置闭环**：repair 条目按原因修复后重跑审计直至全绿；retire 与
  unsolvable 条目交人工审阅定夺退役或重写；退役结论经任务摄入管线
  （`--retire`）落进 L1 候选清单，人工审阅为最终闸门。
- 零第三方依赖；`--card` / `--family` 可只审计指定卡或族；`--self-check`
  内置迷你卡全流程自检（不依赖 data/l2b 实库内容）。

## 关键行为

- 主干链：卡池目录扫描（缺省 `data/l2b/cards`）→ 逐卡三类静态检查
  （尺子有效只读卡面、镜像可构建装配工作区、隐藏测试绿需可用工作区，
  镜像不可构建时隐藏测试检查 skipped）→ 确定性抽样派发可解性复验 →
  动作判定与计数 → `needs_attention` 阈值判定 → health.json + report.md
  落盘 → `ingest.py --retire` 消费 health.json 标退役（报告缺失时摄入侧
  整段跳过，不报错）。

## 代码锚点

- 主实现：`evaluation/benchmark_audit.py`
- 单源符号：`audit_card`（单卡检查）、`solve_check`（盲解复验）、
  `audit_pool`（池级审计与报告落盘）、`sample_ids`（确定性抽样）、
  `current_quarter`（UTC 季度标签）
- 复用单源：`evaluation/l2b_validate.py`（load_card / safe_extract_tar /
  coverage_of / NFR 基线握手——审计与出题门同一把尺）
- 消费方：`evaluation/ingest.py`（`--retire` 退役标记）、
  `evaluation/ingest_config.yaml`（`retire.audit_report` 缺省指向
  health.json）；协议口径 `docs/help/guides/ablation-protocol.md` §9
- schema 与模板：`evaluation/reports/benchmark_audit_schema.json`、
  `evaluation/reports/benchmark_audit_template.md`
- 守卫测试：`tests/test_benchmark_audit.py`（黑盒 CLI 契约用例：损坏检出、
  阈值触发）

## 溯源

- 2026-12-31 add-benchmark-audit-cadence（spec/changes/add-benchmark-audit-cadence/）：新建能力页——季度四类机械检查（镜像可构建 / 隐藏测试绿 / 尺子有效 / 抽样可解性复验）、ok / repair / retire / unsolvable 动作词表、10% 阈值告警、health.json + report.md 双产物、经 ingest --retire 落退役标记。
