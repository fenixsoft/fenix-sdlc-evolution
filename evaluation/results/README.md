# evaluation/results/ — 机器人维护者结果卡

> SPEC: `add-pace-acceptance-and-robot-maintainer`（design D3）。结果卡是机器人
> 维护者对每条 evo 候选的决策审计载体：预测 → 物化 → dev 子集评测 → PACE
> 序贯接受门裁决 → 执行，全链路一条卡说完，随时可人工复核。

## 落点与形态

- 每条 pending 且含草稿的 evo 条目一张卡：`evaluation/results/<item_id>.json`
  （item_id 经路径安全清洗，卡内 `item_id` 保留原值）。
- 卡为运行时证据链：随轮询增量漂移，**不入库**（`.gitignore` 已覆盖
  `evaluation/results/*.json`）；本 README 登记 schema 本身。
- 卡按「累积 → 复算」更新：hold 条目每轮把新批次配对差并入 `accumulated`，
  用同卡重算决策，e-process 跨批次累积（同格配对、允许提前停）。

## 状态枚举（`status`）

| 状态 | 含义 | POST 行为 |
| --- | --- | --- |
| `accepted` | 序贯门 commit 且全部非劣维度通过 | `--live` 发 `POST /api/evolution/accept` |
| `rejected` | 护栏越线一票否决 | `--live` 发 `POST /api/evolution/reject` |
| `hold` | no-commit（无效应预算耗尽 / 非劣不达 / 配对不足 / 预算耗尽复算） | 不发 POST，下轮继续累积 |
| `unpredicted` | 草稿 proposal 无 `## Prediction` 围栏（或字段校验不过） | dry-run 与 `--live` 均不发 POST |
| `unmaterialized` | prediction 在场但草稿无可物化的 git diff 围栏 | 同上，不自动接受 |
| `eval_failed` | proposal 拉取失败 / 评测通道异常 | 不发 POST，下轮重试 |

`accepted` / `rejected` / `unpredicted` / `unmaterialized` 为终态卡：后续轮询
跳过重处理（history 追加「终态卡跳过重处理」）。

## 字段

| 字段 | 说明 |
| --- | --- |
| `schema` | 固定 `robot-maintainer-card/1` |
| `item_id` / `project` / `title` | 来自 `GET /api/evolution/items` 摘要 |
| `mode` | 本轮运行模式：`dry-run`（缺省）或 `live` |
| `posted` / `post_result` | 是否实际发出 POST 与响应体（dry-run 恒 false；POST 失败记 `{"ok": false, "error": …}`，下轮重试） |
| `prediction` | `## Prediction` 围栏解析结果：`{metric, direction, magnitude, horizon, basis}`；无预测为 null（卡标 `unpredicted`） |
| `verified` | 预测回填（研究稿 §6.3）：决策 accept 且累积 improvement 均值方向与预测一致 → `true`；accept 但方向不符 → `false`（「碰巧涨了 = 未理解」）；其余（hold / unpredicted / 指标不可测）→ `null`，禁 0 伪装 |
| `materialization` | `{status, patch, sha256, arm, reason}`：物化为候选补丁臂（`robot_<item_id>`，patch 绝对路径登记 `robot_arms.yaml` 臂视图）或 `unmaterialized` 附原因 |
| `accumulated` | 累积评测状态：`adjudication_metric`（预测指标）、`adjudication_diffs`（方向符号化后的配对 improvement 差序列，观测序）、`ni_dims`（各非劣维度差序列与不可测原因）、`n_pairs`、`eval_batches`（每轮批次标签与新增对数） |
| `decision` | `acceptance.evaluate` 全量输出：`decision`（accept/reject/hold）、`stage`、`adjudication`（e-process 轨迹 / 界限 / commit_at / clip 计数）、`non_inferiority`（逐维度）、`guardrails`（违规项 / 值 / 线）、`evidence_trace`（阶段序轨迹） |
| `guardrails` / `guardrails_coverage` | 本轮评测通道护栏值（`pseudo_fix_rate` / `misfix_rate`；机制不在场 null）与机制在场占比 |
| `history` | 每轮处理追加一行（cycle / mode / status / stage / n_pairs / ran_eval / posted / note） |

## 与接受门的关系

- 接受规则本体见 `evaluation/acceptance.py`（testing-by-betting e-process，
  假提交水平 α=0.10，决策界限 1/α=10；非劣界 m=0.05；护栏线
  pseudo_fix / misfix / fabrication 全零）；参数冻结与运行法见
  `docs/help/guides/ablation-protocol.md` §5.5。
- 决策可离线复算：把卡内 `accumulated` 组装为 acceptance `--run` 的输入
  JSON（adjudication / ni-dims / guardrails 三份），输出应与卡内 `decision`
  同源一致。
- 卡只是评测侧记录，**不写入 fenix**：接受 / 拒绝动作仅经既有
  `POST /api/evolution/accept|reject` 端点（`--live` 且决策终局时），
  「允许框架自改进」开关保持关闭。
