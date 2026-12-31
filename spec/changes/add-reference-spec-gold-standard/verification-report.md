# 验证报告：add-reference-spec-gold-standard

> ⚠️ 本报告由框架于 2026-12-31T09:45:50Z 自动合成（裁决 Agent 未写报告，已由框架合成），内容为结构化验证产物（report.json / .fenix-run-result.json）的忠实渲染。
> 报告时效标记（判定本报告是否属上一轮）：合成源轮次指纹：report.json@2026-12-31T09:45:50.050929+00:00+run-result@mtime1798710350097606765

## 结论：✅ 通过（verified）

**状态：verified — 10/10 场景通过，0 失败，0 错误（全部场景通过）**

全绿快道: 10/10 场景通过、0 失败 0 警告——无分类对象，跳过 judge 机械 verified

| 指标 | 数量 |
| --- | --- |
| 通过 | 10 |
| 失败 | 0 |
| 错误 | 0 |
| 产品 Bug | 0 |
| 本链增量 Token（输入） | 3.58M |
| 本链增量 Token（输出） | 0.10M |


## 场景结果

| 场景 | 描述 | 状态 | 失败断言 | 分类 |
| --- | --- | --- | --- | --- |
| refgold-compare-two-cards-diff | 两臂对照差值表：fixture 2 完整卡（fx-api/fx-cli，各带六件卡 + reference_spec.md + fenix 四件套）跑 reference_spec_compare.py 真实 CLI 面（--manifest/--fenix-specs-root/--limit/--timeout/--runner-cmd/--work-root/--out-dir，spec/changes/add-reference-spec-gold-standard/specs/reference-spec-gold/spec.md:3-8 Requirement 两臂对照/Scenario 差值表；tasks.md:22 1.1），--runner-cmd 注入假 runner（fenix 臂写 buggy 实现 180 tokens、reference 臂写正确实现 120 tokens），hidden_tests.py 随卡判定，不派真 agent；metrics.json 每卡 pass_diff/tokens_diff 为数值、aggregate.pass_deficit CI 字段存在、report.md 落盘于 out-dir（CI 字段口径 evaluation/bootstrap_ci.py:83-93 paired_bootstrap_ci 返回 ci95/point_estimate） | pass | 0/4 | - |
| refgold-skip-null | 缺参考 null 口径（D2）：fixture 3 卡 = fx-ok（完整 + fenix 四件套）+ fx-noref（卡目录缺 reference_spec.md）+ fx-nofenix（卡完整但 fenix_specs 目录缺失），跑 reference_spec_compare.py 真实 CLI 面（--runner-cmd 注入假 runner（fenix 臂写 buggy 实现 180 tokens、reference 臂写正确实现 120 tokens），hidden_tests.py 随卡判定，不派真 agent）；两缺件卡条目 skipped true、gap null 且 skip_kinds 分别含 missing_reference_spec/missing_fenix_artifacts，fx-ok 正常出数值差（spec/changes/add-reference-spec-gold-standard/specs/reference-spec-gold/spec.md:10-15 Requirement 缺参考处理/Scenario null 口径；design.md:14 D2） | pass | 0/2 | - |
| refgold-select-top10-fallback | D3 选卡规则顺延补位：fixture manifest 11 条目，fx-bad 排首且结构缺件（去 card.yaml，l2b_validate 六件/必备键校验判无效），fx-c01..fx-c10 有效卡完整；跑 reference_spec_compare.py 真实 CLI 面 --limit 10（--runner-cmd 注入假 runner（fenix 臂写 buggy 实现 180 tokens、reference 臂写正确实现 120 tokens），hidden_tests.py 随卡判定，不派真 agent）；入选清单 = fx-c01..fx-c10（manifest 顺序前 10 有效卡），invalid_skipped 记 fx-bad，counts.selected=10，报告含入选卡清单且 fx-bad 不出现（design.md:15 D3；tasks.md:22 1.1；manifest schema data/l2b/l2b_manifest.json l2b-manifest/1） | pass | 0/3 | - |
| refgold-reproducible-rerun | 复现性：同 fixture 2 卡（六件齐全 + fenix 四件套）连续两次真实 CLI 运行（--runner-cmd 注入假 runner（fenix 臂写 buggy 实现 180 tokens、reference 臂写正确实现 120 tokens），hidden_tests.py 随卡判定，不派真 agent），两份 metrics.json 剔除运行期元数据（generated_at/out_dir/臂 workspace 路径）后逐字节一致，report.md 剔除生成时间行与 out-dir 后一致（配对 bootstrap 固定 B/seed 纪律，spec/knowledge/domains/ablation-evaluation/bootstrap-statistics.md 规则 1、evaluation/bootstrap_ci.py:65-93 B=10000 seed=42 random.Random 固定种子逐位可复现） | pass | 0/2 | - |
| refgold-committed-batch-artifacts | 真实 10 卡批次产物在库：evaluation/reports/reference_spec_gold/reference_spec_gold_metrics.json 与 reference_spec_gold_report.md 存在且结构合规——每卡条目要么可比（数值差）要么 skipped true + gap null，报告含入选卡清单与实际 n（不足 10 时标 n 与功效，design.md:17 Risks），n 不锚死 10（fenix 四件套前置产物可能不全，design.md:5 输入约定）（tasks.md:27 2.1）。本 SPEC 交付物为 CLI 脚本/报告/文档，无页面渲染元素；候选 author-l2-greenfield-requirement-cards（design.md:3）为上游数据卡 SPEC 标识，声明纯展示不可交互 | pass | 0/4 | - |
| refgold-tests-contract-green | 契约测试绿：python3 -m pytest tests/test_reference_spec_compare.py -q 全过；黑盒 CLI 契约形态（subprocess 驱动、tmp 自造夹具、不触真实 run_bare 执行、不碰网络），对齐 tests/ 回归防线纪律（spec/knowledge/domains/ablation-evaluation/regression-suite.md 规则 1-3；tasks.md:23 1.2） | pass | 0/2 | - |
| refgold-tests-full-suite-green | 全套件绿：python3 -m pytest tests/ -q 全过，新工具测试入套件不破坏既有工具契约（spec/knowledge/domains/ablation-evaluation/regression-suite.md 关键行为：稳定全绿才可入契；tasks.md:23 1.2） | pass | 0/2 | - |
| refgold-protocol-doc-section | 协议文档修订：docs/help/guides/ablation-protocol.md 新增参考 SPEC 金标对照小节，含两臂口径、选卡规则、null 口径、差值与 CI 解读四要素；章节号随文档实际编号不锚死（tasks.md:28 2.2；spec/knowledge/domains/ablation-evaluation/ablation-protocol.md 规则：协议文档与实现同步定稿维护） | pass | 0/2 | - |
| refgold-readme-registration | README 登记：evaluation/README.md 模块表登记 reference_spec_compare.py（模块职责 + 用法 + reports/reference_spec_gold/ 目录约定）（tasks.md:29 2.3；模块表形态 evaluation/README.md:6-17 既有行） | pass | 0/2 | - |
| refgold-empty-runs-controlled-fail | 容错受控失败：产品 CLI 无 --runs 聚合面（聚合由工具自身派发两臂实现），容错语义映射为基架输入缺失面——--manifest 指向不存在文件 → 受控报错退出（ScaffoldError 退出码 1，stderr 含「基架错误」「manifest 不存在」指向缺失面，非 Traceback 崩溃），对齐评测工具容错语义「输入缺失报错非 0」与退出码口径（spec/knowledge/domains/ablation-evaluation/regression-suite.md 规则 2；evaluation/l2b_validate.py:25-26 退出码口径；tests/test_reference_spec_compare.py test_missing_manifest_is_scaffold_error 同型） | pass | 0/4 | - |

## 本轮场景集变更

当前稳定场景集共 10 个（第 1 轮）。

- 首轮写入 10 个场景

