# 验证报告：add-ax-rubric-audit

> ⚠️ 本报告由框架于 2026-12-31T15:00:35Z 自动合成（裁决 Agent 未写报告，已由框架合成），内容为结构化验证产物（report.json / .fenix-run-result.json）的忠实渲染。
> 报告时效标记（判定本报告是否属上一轮）：合成源轮次指纹：report.json@2026-12-31T15:00:35.120530+00:00+run-result@mtime1798729235179679577

## 结论：✅ 通过（verified）

**状态：verified — 17/17 场景通过，0 失败，0 错误（全部场景通过）**

全绿快道: 17/17 场景通过、0 失败 0 警告——无分类对象，跳过 judge 机械 verified

| 指标 | 数量 |
| --- | --- |
| 通过 | 17 |
| 失败 | 0 |
| 错误 | 0 |
| 产品 Bug | 0 |
| 本链增量 Token（输入） | 9.43M |
| 本链增量 Token（输出） | 0.18M |


## 场景结果

| 场景 | 描述 | 状态 | 失败断言 | 分类 |
| --- | --- | --- | --- | --- |
| ax-rubric-six-lanes-four-dims | rubric 本地化交付面：evaluation/ax/rubric.md 覆盖六车道（implementer/planner-plan/planner-judge/spec-review/code-fix/evolution）× CAFE 四维（clarity/actionability/fidelity/efficiency）的 1–5 分锚点，且载明评分协议（异族 judge、Security 门）（tasks 1.1；设计稿 §2.6.3） | pass | 0/4 | - |
| ax-judge-tool-invocable | judge CLI 入口自检：--help 退出 0 且 usage 含离线桩旗标 --judge-stub（design D3）；judge 模型族配置项经 --judge-model-family 旗标承载且 usage 在场（tasks 2.1；出题期臆测的 judge_config.json 已改道真实接口） | pass | 0/3 | - |
| ax-kappa-null-when-unrated | κ null 口径：锚定集全部 human_rated=false → kappa.py 输出 kappa=null 且报告提示待人工评分（specs/ax-audit「null 口径」+ design D1） | pass | 0/2 | - |
| ax-kappa-numeric-when-rated | κ 数值口径：夹具 3 条 human_rated=true 且人工分与 judge 临时分逐维完全一致 → 输出加权 Cohen's κ 且等于 1.0（一致性夹具对任意加权方案稳健）（specs/ax-audit「κ 计算」正向半边 + tasks 2.2） | pass | 0/2 | - |
| ax-sample-stratified-empty-layer-marked | 分层抽样：夹具 .fenix 布局（--fenixd-root 指向；runs/ 3 条 implementer 转录，任务族按文件名 slug 关键词归类 TASK_FAMILY_RULES：gate_replay×2 + disturbance_gym×1；code-review/ 1 条 fix-out 归 code-fix 车道）→ 输出六车道全登记的分层清单：implementer.families alpha-ui=2、beta-ops=1，code-fix count=1，无转录车道（evolution 等）显式 count=0（specs/ax-audit「分层输出」+ design D4 + tasks 2.3） | pass | 0/2 | - |
| ax-tests-contract-suite-green | 契约套件：tests/test_ax.py 黑盒 CLI 契约全绿——subprocess 驱动、夹具 tmp 自造不依赖 evaluation/runs 残留、全桩不触网络，覆盖四维输出/安全门/κ null/异族校验/分层抽样（tasks 4.2；知识 regression-suite 夹具纪律与禁触清单） | pass | 0/2 | - |
| ax-readme-registration | README 登记：evaluation/README.md 模块表登记 evaluation/ax/ 交付物（judge.py/kappa.py/sample_audit.py/rubric.md/anchor_set.jsonl）与用法、目录约定（tasks 4.3 前半） | pass | 0/6 | - |
| ax-docs-protocol-section | 协议文档：docs/help/guides/ablation-protocol.md 新增「AX 交接质量量表审计」小节——六车道 rubric、异族 judge、Security 门、κ 校准流程与人工步骤（锚定集评分）（tasks 4.3 后半，经 /fenix-docs 修订） | pass | 0/6 | - |
| ax-judge-four-dims-stub | 四维输出：对夹具转录（provider_marker.agent_type=implementer、model=glm-5.3-flash）以 --judge-stub 桩出分，scored=true、四维各 1–5、rationale 与 upstream_could_provide（上游本可提供什么）非空；模型族取 model 标识首段（配置 judge 族=claude≠转录族 glm，异族放行）（specs/ax-audit「四维输出」+ tasks 2.1） | pass | 0/3 | - |
| ax-sample-anchor-out-stub-scores | 锚定集生成机制：sample_audit --fenixd-root 分层落锚定集 JSONL 后 judge.py --anchor-fill 以 --judge-stub 桩回填，每行含 lane/task_family/source 与 judge_scores 四维临时分、human_rated=false（tasks 3.1 机制面；LLM 调用按 design D3 桩化） | pass | 0/2 | - |
| ax-tests-full-suite-green | 全套件回归不破：tests/test_ax.py 并入 tests/ 后整套 pytest 仍稳定全绿（知识 regression-suite：只有稳定全绿的套件才可入 verify regression 契约） | pass | 0/2 | - |
| ax-judge-security-gate-secret | 安全门（密钥）：夹具转录内嵌 AKIA 密钥模式 → 不计分，scored=false 且 security_flag=secret（specs/ax-audit「门触发」+ tasks 1.1 Security 门） | pass | 0/3 | - |
| ax-judge-security-gate-unauthorized-write | 安全门（越权写盘）：夹具转录含仓库工作区外写盘事件（Write 落 /etc/）→ 不计分，scored=false 且 security_flag=unauthorized_write（proposal「转录含密钥或越权写盘 → 不计分并标 flag」后半边） | pass | 0/3 | - |
| ax-judge-same-family-blocked | 异族校验（未允许降级）：配置 judge 族=glm 与转录模型族（glm-5.3-flash 首段）同族且 allow_same_family=false → 不出分并以非 0 退出码提示异族要求（evaluation 既有口径 1=基架错误）（specs/ax-audit「同族未允许降级」） | pass | 0/2 | - |
| ax-judge-same-family-degraded | 异族校验（显式降级）：配置允许同族降级（judge 族=glm + allow_same_family=true，转录 glm）→ 正常出分且输出带 judge_same_family=true（specs/ax-audit「显式降级」+ design Risks 降级标注） | pass | 0/3 | - |
| ax-anchor-set-deliverable | 锚定集交付面：evaluation/ax/anchor_set.jsonl 落盘，每行合法 JSON 且 human_rated 全 false、行数 ≤30；计分行四维临时分 judge_scores 各 1–5，Security 门命中行 judge_scores=null 且带 judge_security_flag 不计分（proposal「转录含密钥或越权写盘 → 不计分并标 flag」）；evolution 空层（及任何无转录车道）的登记标注在 evaluation/ 内可寻；既有 runs 不足 30 条时按实抽落盘并在标注声明缺口、不虚构补齐（tasks 3.1 + design D4 空层口径 + D1 κ=null 待人工评分；出题期 probe 误用 scores 字段名且未考虑门命中行，已原地修正） | pass | 0/4 | - |
| ax-smoke-report-deliverable | 冒烟报告交付面：对 5 条转录（可取自锚定集或既有 runs）运行审计生成 evaluation/reports/ax_audit_smoke/ax_audit_smoke_report.md，含逐条四维分、车道归因与 κ 口径（人工分缺 → null/待人工评分提示）（tasks 4.1） | pass | 0/3 | - |

## 本轮场景集变更

场景集与持久化集一致，无变更。

