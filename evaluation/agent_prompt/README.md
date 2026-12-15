# agent_prompt/ — agent 提示词重构实验（契约清单 + 门禁 + 分阶段臂）

> 状态：**v2a 候选已产出并通过全部门禁**（2026-12-15，`v2a/agents/` + `v2a/CHANGELOG.md` + `v2a/GATES.md`，臂 `agents_v2a` 已登记 arms.yaml）；重放度量（每格 ≥2 次，约 60 run）待用户批准预算后启动。
> 用户决定：v2a 对 17 个文件全部执行（出处标签移出 + 重复陈述删除）。
> 发现：implementer.md 被 `tests/fixtures/harness_claude_snapshot.json` 逐字节锁定——v2a 保留其 v1 原样，v2b 须连同快照一起处理。

## 1. 问题量化（2026-12-14 实测）

| 维度 | 数据 |
|---|---|
| 规模 | 17 文件 / 213KB / 2,190 行；13 个在 `AGENT_PROMPT_FILES` + knowledge-distill = 14 运行时角色（另 3 个 knowledge 辅助模板） |
| 增长 | 10-01 128KB/12 → 11-01 163KB/13 → 12-01 210KB/17（无长度预算；知识页有 150 行硬顶，agent 模板没有） |
| 规则密度 | code-fix 74 MUST/50 MUST NOT；code-review 72/44；implementer 47/25；evolution 41/23；planner-judge 15 处「强制」 |
| 派发 prompt 构成（370 条归档 run） | 动态注入段占比：implementer 57% / planner-plan 79% / code-fix 70% / planner-judge 36% / self-review 98%——**只压静态模板收益上限 30–45%** |
| 成本结构 | 输入 tokens 96% 为缓存读（25.1M in / 24.2M cached）；真正代价是输出 tokens（code-fix p50 41K、implementer 46K、evolution 80K）、轮数/墙钟、指令稀释、人类维护 |
| 契约耦合 | `contracts/_index.json`：load-bearing 字面量 / 占位符 / JSON 键 / 静态短语锁（tests 中 assertIn 且在静态模板内）/ code_refs |

## 2. 三类内容与重构方法：契约保持的压缩

每个 agents/<x>.md 分三区：**契约**（schema/枚举/路径/标记串——代码按它校验，逐字冻结）、**策略**（行为规则——实验对象）、**出处**（SPEC 标签/事故叙述/评审条目——v2a 阶段移出到 `agents/PROVENANCE.md` 侧车）。

门禁链（改动前 → 后）：
1. `contract_inventory.py --fenixd-root <钉扎检出>` 生成/刷新契约清单（零 LLM 成本）；
2. `lint_agent_contracts.py --agents-dir <候选>`：REQUIRED（占位符 + load-bearing 字面量 + JSON 键）缺一即 fail；ADVISORY（静态短语锁）报告；
3. 在打了 agents_* patch 的外科医生 worktree 里跑 fenixd 测试套件：`pytest tests -k "prompt or template or agent or guard"`（真正的大门——96 个测试文件读模板）；
4. 制作为 patch 臂（`evaluation/arms/agents_v2a.patch`，钉扎检出上 `git diff -- agents/`），`--check-arm` 双向幂等；
5. 在 Path 2 重放上按协议 §5.2 非劣性判定。

双语：zh/en 两版从同一契约清单生成，`lint_agent_contracts.py --compare <zh> <en>` 要求 REQUIRED 集合零漂移。

## 3. 覆盖事实（决定哪些 agent 在哪量）

- Path 1（SWE-bench 执行器）用内联临时 prompt，**不经过 agents/*.md**——agent 实验只能在 Path 2 量。
- Path 2 重放（ready 起步 + 冻结集注入，协议 v2.1）热路径：implementer / 验证引擎（零 LLM）/ planner-judge / code-fix（+ 条件触发的 arbiter / dispute-judge / administrator）。**不在重放内**：planner-plan（冻结复用短路出题）、spec-review（ready 前）、knowledge-distill/backfill（push 后）、self-review / evolution（周期）、fast-track（模式特定）、verifier（legacy）。
- 离热路径载具：planner-plan——对 30 份四件套离线出题 v1 vs v2，比 token/轮数/场景数/schema 合法率；spec-review——重放改从 reviewing 起步；knowledge-distill——归档 SPEC + P 期知识快照 → 与归档蒸馏页对比；evolution/self-review——回放归档日评输入；arbiter/dispute-judge/administrator——从 494 条裁决记录回放事故。

## 4. 分阶段臂

| 阶段 | 内容 | 载具 | 风险 | 判定 |
|---|---|---|---|---|
| v2a | 出处段移出 + 去重（模板与动态驳回段重复的规则只留一处） | Path 2 | 低 | 非劣性 N=5 + 连续辅指标不劣化 |
| v2b | 策略段重写（更短；「精简版依赖动态驳回反馈」假设） | Path 2 | 中 | 同上 + 校验驳回次数不升（绊线） |
| en | 被接受 v2 的英文版（en-v2 vs zh-v2 同内容） | Path 2 | 中 | 语言效应隔离；REQUIRED 零漂移 |
| 离热路径 | 各自离线载具（§3） | 离线 | 分散 | 各载具自定 |

不建议 14 个 agent 各做一臂：Path 2 上只有触发率 ≥30% 的车道可度量。

## 5. 度量与预注册判定（协议 §5.2）

- 主指标（非劣性）：冻结期望 pass 集保持率，配对差值 95% CI 下界 > −N（初始 N=5，噪声底线后复核）；
- 辅指标：rounds、输出 tokens、wallclock、场景级保持率、`cost_per_pass`；「改善」= 输出 tokens 或 rounds 显著下降且 CI 排除 0；
- 绊线：judge 校验驳回/重试次数上升 = 契约区被伤；零新增 blocked/breaker；
- 重复次数由 `repeatability.py` 的噪声底线决定。**P1 实测噪声底线（2026-12-15，6 格 × 3）**：格级 verdict 一致率 5/6（1 格 fail/pass/pass 翻转，源于一次 blocked 停靠），场景保持率组内 SD 0.102（组间 0.300，信噪比 ≈ 3），rounds 组内 SD 0.26，墙钟组内 SD 15 分钟。含义：① 单次 n=30 的二元 verdict 对比连 10 点级差异都不可靠——agents_* 臂每格至少 2 次（配对向量取均值）；② N=5 点与组内 SD 同量级，二元非劣性界建议复核为 8–10 点，或改用场景保持率/rounds/输出 tokens 的连续指标等价界（功效更高）；③ 「缺失=回归」单列（judge 的 remove_reason 移除行为）作为 judge 策略改动的绊线。

## 6. 防再失控（流程改动，独立 SPEC 候选）

1. 晋升 lint 加 prompt 预算（类比知识页 150 行硬顶）：静态模板 ≤120 行；动态段逐项列账；
2. 规则：代码能硬校验的不写进 prompt，只写进动态驳回段；事故教训优先沉淀到知识层；
3. 契约清单为 zh/en 单一源，`--compare` 防漂移；
4. 季度 sunset 评审走 self-review 车道。

引擎就是 fenixd 的自进化回路（593 条归档里 186 条 evo-*）：self-review 发现事故 → evolution 复核 → evo SPEC → implementer 往 prompt 加「（强制）」段 → 测试锁短语。不改流程，v2 会再长回去。
