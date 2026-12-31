# L2B 绿地需求卡作者报告（author-l2-greenfield-requirement-cards）

> 生成：2026-12-31 · 工具：`python3 evaluation/l2b_validate.py`（self-check 与全量 validate 均本地复跑通过）
> 结论：**30 卡全部 valid**（hidden_all_pass / nfr_all_pass / `--coverage` 覆盖对账全绿）；盲解整段 `skipped`（bare_agent 臂未就绪，design D3 预期行为）。

## 1. 分布表

6 族 × 5 卡，每族按预期验证场景数（REQ 数）三档分布：**≤3 两张 / 4–8 两张 / >8 一张**。

| 族 | 卡数 | 档位分布 | REQ 合计 | 隐藏测试合计 | seed/ 件 |
| --- | --- | --- | --- | --- | --- |
| web | 5 | low×2 / mid×2 / high×1 | 27 | 28 | 0 |
| api | 5 | low×2 / mid×2 / high×1 | 27 | 27 | 0 |
| cli | 5 | low×2 / mid×2 / high×1 | 27 | 27 | 0 |
| lib | 5 | low×2 / mid×2 / high×1 | 27 | 27 | 0 |
| migration | 5 | low×2 / mid×2 / high×1 | 27 | 27 | 5 |
| cross | 5 | low×2 / mid×2 / high×1 | 27 | 27 | 5 |
| **合计** | **30** | 12/12/6 | **162** | **163** | **10** |

逐卡明细以 `data/l2b/l2b_manifest.json` 为准（字段：family / tier / req_count / hidden_test_count / seed；由 `l2b_validate.py --emit-manifest` 按卡目录实况生成，非手填）。

## 2. 验证结果（validate 全量口径）

- 命令：`python3 evaluation/l2b_validate.py --coverage`（覆盖缺口按判定门计）→ `cards=30 valid=30 invalid=0`。
- 每卡四步：结构六件校验 → 安全解包 reference.tar → 参考实现上 hidden_tests.py 全绿 + nfr_tests.py 全绿 → `# covers: REQ-x` 对账无缺口。
- 卡自洽：每张卡的隐藏测试在参考实现上全部通过（162 REQ / 163 条测试），NFR 三个维度（可维护性异味密度、安全规则零违例、性能预算）在参考上亦全绿。
- fixture 级契约测试：`tests/test_l2b_validate.py` 4 例（通过 / 失败 / 缺覆盖 / manifest 计数）随仓库回归套件运行。

## 3. 盲解结果

| 项 | 值 |
| --- | --- |
| 模式 | `--blind-solve`（默认关闭，design D3） |
| bare_agent 臂 | **未就绪**（`evaluation/arms/arms.yaml` 尚无该臂，SPEC add-bare-agent-control-arm 未实现） |
| 本次结果 | **30 卡全部 `blind_solve: skipped`**，不阻塞 30 卡主交付 |
| 臂就绪后 | validate 将对每卡：空工作区预置 spec.md（migration/cross 族先解入 seed/）→ 经 `--blind-cmd` 派裸 agent → 对盲解产物跑同一套隐藏测试，逐卡记录 `blind_solve: pass/fail` 于结果 JSON |

> 注：默认盲解命令模板假设经 `run_replay.py --arm bare_agent` 派发；该臂落位若派发契约不同，以 `--blind-cmd` 覆盖，验证器其余流程不变。

## 4. 已知局限（诚实声明）

1. **出题人偏差**：30 卡由单一 agent 在同一轮起草，REQ 风格（「规则 + 边界 + 防御」三段式）存在同构风险；族内主题已刻意分散（渲染 / 校验 / 同步 / 计费等 30 个不同场景），但「真实风格不完整需求」的不完整度梯度未做系统标定。approve 门人工复核应重点抽查REQ 语义歧义度。
2. **契约绑定面**：隐藏测试须绑定最小入口契约（模块路径 / 函数签名 / CLI 形态），spec.md 的「固定契约」段即此绑定面——这使卡并非纯文本可解，盲解 agent 须按契约交付；「实现无关」仅指行为需求不约束内部设计。
3. **NFR 性能维度噪声**：性能阈值为「参考 ×3 + 100ms（best-of-3）」，跨机器负载波动下预算宽松；该维度用于拦截量级劣化，不是精细基准。
4. **安全规则集有限**：stdlib ast+re 固定规则（dynamic-exec / shell / pickle / 硬编码凭据 / SQL 拼接），不含数据流污点分析；ISO 5055 基线在 card.yaml 中为结构性声明（零违例 + 规则集标识），非完整 5055 映射。
5. **盲解未执行**：可解性目前仅由「参考实现全绿 + 契约显式」间接保证，未经独立盲解 agent 实证；bare_agent 臂就绪后须补跑（见 §3），届时的盲解通过率是本批卡质量的真实度量。
6. **单语言单栈**：全部卡为 Python 3 标准库栈（回归环境零第三方依赖约束，design D5），跨语言泛化不在本批范围。

## 5. 产物清单

- 卡目录：`data/l2b/cards/<family>-<nn>/`（六件：spec.md / hidden_tests.py / nfr_tests.py / reference.tar / card.yaml / reference_spec.md；migration / cross 族另含第 7 件 `seed/`）。
- 清单：`data/l2b/l2b_manifest.json`。
- 验证器：`evaluation/l2b_validate.py`（`--coverage` / `--blind-solve` / `--emit-manifest` / `--self-check` / `--json-out`）。
- 契约测试：`tests/test_l2b_validate.py`。
- 协议文档：`docs/help/guides/ablation-protocol.md` §4（L2 路 B 卡验收口径）与「人工步骤：卡质量复核」一节。
