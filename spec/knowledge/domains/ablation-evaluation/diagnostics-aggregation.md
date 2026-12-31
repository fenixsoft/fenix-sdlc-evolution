# 诊断层聚合与阶段成本归因
<!-- knowledge: capability=diagnostics-aggregation rev=1
     sources=spec/changes/add-diagnostics-aggregation -->

从运行记录、归档转录与 fenixd 管理事件里算出 v3 诊断层六键——只解释
结果层变动的原因，不参与裁决，是三层度量口径的归因底座。

## 规则

- 诊断层接通六键：`tokenomics_stage_attribution`（阶段 token 归因）、
  `harness_tax`（组件成本）、`gate_hit_rates`（门命中率）、`flaky_rate`、
  `oracle_strength_dist`（断言强度分布）、`noise_floor`（批次噪声底线）。
- 范围外四键 `dora_four_keys` / `flow_five_metrics` /
  `mutation_kill_rate` / `coverage` 输出 null，段内 status 元数据键注明
  各自的来源 SPEC，不与本层重复接值。
- 阶段归因：按车道→阶段映射输出各阶段 token 分布，各阶段之和恒等于
  总 token（Σ stage_tokens = tokens.in + tokens.out）。
- harness_tax：usage 事件只有输入/输出总量，组件成本按相邻调用差分
  近似，拆出 system prompt / 工具定义 / 累积上下文三类组件键。
- null 纪律：usage 事件缺失或全 0 时，harness_tax 与阶段归因均输出
  null；任何缺口字段不以 0 伪装。
- oracle 强度分布：对冻结场景集断言做三档简化分类——弱（仅存在性 /
  可见性 / 状态码类断言）、中（含具体期望文本）、强（json_path +
  expected / file_content / json_schema / 多断言组合）；输出 weak /
  medium / strong 计数。
- 门命中率：输出各类门（声明 lint / 完成度门 / 交付物门 / 零变更 /
  blocked-env）的命中次数与率。事件源三通道：
  `.fenix/admin_state_history.json` changes 数组（晋升计数，lint 拒绝标记为
  分子）、运行记录 daemon_final_status / blocked_parked（blocked-env
  门）、`.fenix/hook_audit.jsonl`（hook 失败附记）；事件缺席的门类输出
  null，不 0 伪装。
- flaky_rate 与 noise_floor 取格级口径，与 repeatability 的
  cell_verdict_agreement 同源：重复格内判定不一致即计入。
- 输入面：per-run 沙箱转录（`.fenix/runs/*.jsonl`）由 run_batch 的
  `_archive_artifacts` 尾部归档到 `<run>.artifacts/runs/`，纯增量——只
  新增 runs/ 子目录，不动既有归档候选与消费方。
- CLI 入参：`--fenixd-root` 传入门事件源根（缺省门事件通道缺席）；
  `--rulers` 传入冻结场景集目录，不传则 oracle_strength_dist 为 null，
  不自动探测仓内目录以保持封闭性。
- 既有契约零破坏：`--schema v2` 输出无 diagnostics 段，v2.1 三段与
  退出码语义照常。

## 代码锚点

- 主实现：`evaluation/diagnostics.py`（单源符号 `stage_attribution` /
  `harness_tax` / `oracle_strength_dist` / `gate_hit_rates` /
  `flaky_rate` / `noise_floor` / `diagnostics_section`）
- 接入点：`evaluation/aggregate_metrics.py`（diagnostics 段装配、
  `_load_gate_sources` 门事件源读取、`--rulers` / `--fenixd-root` 入参）；
  输入面 `evaluation/run_batch.py`（`_archive_artifacts` 转录归档）
- 消费方：`docs/help/reference/metrics-dictionary.md`（诊断层字段口径
  登记）、评测静态观测报告（null 渲染「—」，见
  [评测静态观测报告](eval-observability-report.md)）
- 守卫测试：`tests/test_diagnostics.py`（fixture 契约钉住转录 usage
  字段路径，防 run jsonl 格式随 CLI 版本漂移）；`tests/` 黑盒回归防线
  守住聚合器既有容错契约（见
  [评测工具回归防线](regression-suite.md)）

## 溯源

- 2026-12-31 add-diagnostics-aggregation（spec/changes/add-diagnostics-aggregation/）：新建能力页——诊断六键口径、oracle 三档分类、门命中率三通道事件源、转录归档输入面与 null 纪律
