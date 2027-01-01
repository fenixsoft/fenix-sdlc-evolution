# 序贯接受规则与机器人维护者
<!-- knowledge: capability=pace-robot-maintainer rev=1
     sources=spec/changes/add-pace-acceptance-and-robot-maintainer -->

自进化候选的接受裁决端：机器人维护者轮询 fenix 既有外部接口拿 pending
候选，把草稿物化为补丁臂跑 dev 子集配对评测，用预注册的 PACE 序贯检验
做出 accept / reject / hold 决策并留下完整证据轨迹。

## 规则

- 接受裁决三段有序：护栏一票否决先执行（任一护栏指标 value > line →
  直接 reject），其次序贯门（PACE e-process），最后其余维度非劣性检验。
  决策映射：序贯 commit 且全部非劣通过 → accept；护栏否决 → reject；
  其余（无效应预算耗尽 / 非劣不达 / 配对不足）→ hold——不发 POST，
  下轮继续累积。
- 序贯门参数为冻结的预注册规则，改动须走消融协议文档（§5.5）同步修订：
  假提交水平 α = 0.10（决策界限 1/α = 10）、固定下注比例 λ = 0.5、
  配对预算 30（3 批 × dev 子集 10 格）；预算耗尽仍无决定性证据则 hold，
  如实申报，不追问 p 值。
- e-process 在配对差观测序列上累积：E_t = E_{t−1}·(1 + λ·d̃_t)，其中
  d̃_t = clip(配对差 / scale, −1, 1)（候选 − 现任，无界指标由调用方传
  scale 归一，clip 计数记入证据轨迹）；同格允许跨批次重复配对，允许
  提前停。
- 非劣性检验覆盖其余维度（缺省 retention / rounds / tokens_out /
  wallclock）：H0: μ ≤ −m，m = 0.05（对齐消融协议 §5.2 N=5），同一台
  赌局机制对 (d̃_t + m) 下注（λ_NI = 1.0 满注）；任一维度非劣不达 →
  no-commit，证据轨迹记明未过的维度。
- 护栏指标值为 null（机制不在场）不计越线，按「—」口径记入轨迹，
  禁 0 伪装。
- 缺 prediction 不自动接受：草稿 proposal 无 `## Prediction` 围栏或
  围栏 yaml 非法 → 结果卡标 `unpredicted`，跳过且不发 POST（dry-run
  与 `--live` 均如此）。
- 无法物化不自动接受：草稿文档（design → proposal）提不出 git diff
  围栏 → 结果卡标 `unmaterialized`，跳过且不自动接受。
- dry-run 缺省开：机器人维护者与 fenix 客户端对 fenix 的写操作一律
  显式 `--live` 才发 POST。
- 零核心耦合：对 fenix 的一切驱动走既有外部接口（GET items / draft
  只读 + POST accept / reject 两个既有写端点），不为评测新增 fenix
  gates / 页面 / 端点 / 字段；fenix「允许框架自改进」开关保持关闭，
  不触碰。
- 结果卡落 `evaluation/results/<item_id>.json`，schema
  `robot-maintainer-card/1`，含 prediction / verified / unpredicted /
  unmaterialized 与证据轨迹；终态卡（accepted / unpredicted /
  unmaterialized）跳过重处理。

## 关键行为

- 每个轮询周期七步：GET items 过滤 status=pending 且 has_draft →
  GET draft 取 proposal 解析 `## Prediction` 围栏 yaml（metric /
  direction / magnitude / horizon / basis）→ 物化补丁 → dev 子集
  配对评测 → 差向量按预测方向符号化（improvement = 正向更好）并入
  累积序列 → acceptance.evaluate → 结果卡落盘 +（--live）按决策 POST。
- dev 子集固定 10 格（data/path1|path2 各 5 格，种子 42，缓存
  dev_plan.json），两臂（robot_<item_id> 补丁臂 + baseline）在同一
  plan 上配对，委托既有 `run_batch.py --plan` 执行，配对差向量与
  护栏从本批账本提取。
- 候选物化：diff 围栏落 workspace/patches/<item_id>.patch，登记
  robot_arms.yaml 候选臂视图，由 run_replay.load_arms 合并消费
  （与 meta-eval 臂视图同约定）。
- `--eval-cmd` 为评测注入缝（占位符 {item_id} {patch} {plan} {out}，
  输出同形态 JSON），供离线契约测试与替代评测通道，不触真实批次。
- CLI：`acceptance.py --demo`（内置四结局自校验）/ `--run`（离线复算
  一次决策，审计通道）；`fenix_client.py --base-url URL
  items|draft|accept|reject [--live]`（退出码 0 成功 / 1 FenixAPIError /
  2 用法错误，写操作未加 --live 即用法错误）。

## 代码锚点

- 主实现：`evaluation/acceptance.py`（单源符号 `evaluate`；冻结参数
  DEFAULT_ALPHA / DEFAULT_LAMBDA / DEFAULT_NI_MARGIN / DEFAULT_NI_LAMBDA /
  DEFAULT_BUDGET）、`evaluation/fenix_client.py`（`FenixClient` /
  `FenixAPIError`，DOC_WHITELIST 客户端先行校验）、
  `evaluation/robot_maintainer.py`
- 消费方：`evaluation/run_batch.py`（配对 plan 执行）、
  `evaluation/run_replay.py`（`load_arms` 合并 robot_arms.yaml 臂视图）、
  `evaluation/results/README.md`（结果卡 schema）
- 守卫测试：`tests/test_acceptance.py`、`tests/test_fenix_client.py`、
  `tests/test_robot_maintainer.py`（全 mock + tmp 落点，评测经
  `tests/fixtures/robot_eval_stub.py` 注入缝）

## 溯源

- 2027-01-01 add-pace-acceptance-and-robot-maintainer（spec/changes/add-pace-acceptance-and-robot-maintainer/）：新建能力页——PACE 序贯接受门（护栏一票否决 / e-process 序贯门 / 非劣性三段裁决与冻结参数）、机器人维护者轮询-物化-配对评测-决策流程、fenix 客户端契约与零核心纪律、结果卡 schema
