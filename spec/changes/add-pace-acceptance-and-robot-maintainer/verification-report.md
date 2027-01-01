# 验证报告：add-pace-acceptance-and-robot-maintainer

> ⚠️ 本报告由框架于 2027-01-01T01:49:06Z 自动合成（裁决 Agent 未写报告，已由框架合成），内容为结构化验证产物（report.json / .fenix-run-result.json）的忠实渲染。
> 报告时效标记（判定本报告是否属上一轮）：合成源轮次指纹：report.json@2027-01-01T01:49:05.998883+00:00+run-result@mtime1798768146051232368

## 结论：✅ 通过（verified）

**状态：verified — 16/16 场景通过，0 失败，0 错误（全部场景通过）**

全绿快道: 16/16 场景通过、0 失败 0 警告——无分类对象，跳过 judge 机械 verified

| 指标 | 数量 |
| --- | --- |
| 通过 | 16 |
| 失败 | 0 |
| 错误 | 0 |
| 产品 Bug | 0 |
| 本链增量 Token（输入） | 8.73M |
| 本链增量 Token（输出） | 0.16M |


## 场景结果

| 场景 | 描述 | 状态 | 失败断言 | 分类 |
| --- | --- | --- | --- | --- |
| acc-cli-smoke | acceptance.py CLI 存在且可自检：--help 退出 0；--demo 内置合成序列自校验须演示 commit 与 no-commit 双结局并退出 0，stdout 含 "no-commit" 标记（小写连字形式）。CLI 自检模式与退出码约定（0=commit 判定过 / 3=no-commit 判定不过 / 1=基架错误）沿用 evaluation 工具回归防线口径；参数面（--pairs/--metric/--non-inferiority/--guardrails/--fake-commit-rate/--out）为本场景链定义的验收基准。（出处 tasks.md:26；knowledge bootstrap-statistics --demo 冒烟惯例；specs/pace-robot-maintainer/spec.md「序贯门」） | pass | 0/3 | - |
| acc-commit-improved | 序贯门真改进提交：合成配对序列 10 格中 6 格候选 verdict +4.0、4 格 -0.25（60% 配对格更好，其余维度持平、护栏全 0），acceptance.py --metric verdict --fake-commit-rate 0.10 须在预算内 commit：退出码 0，决策卡 decision=="commit" 且 evidence 证据轨迹非空。（出处 tasks.md:26；specs/pace-robot-maintainer/spec.md「序贯门/真改进提交」；design.md Goals） | pass | 0/4 | - |
| acc-no-effect-no-commit | 序贯门无效应不提交：合成配对序列 10 格 ±0.3 对称无差，acceptance.py 单次运行须预算耗尽 no-commit（退出码 3，仓库判定不过口径），决策卡 decision=="no-commit" 且 evidence 非空；再以同一无差序列复跑 20 次，commit 次数 ≤2 即假提交率不超设定水平 0.10。（出处 tasks.md:26；specs/pace-robot-maintainer/spec.md「序贯门/无效应不提交」；proposal.md 假提交水平 0.10） | pass | 0/6 | - |
| acc-noninferiority-veto | 非劣不达不提交：合成配对序列候选在裁决维度 verdict 真改进（60% 格 +4.0），但其余维度 retention 每格 0.95→0.80 非劣性检验失败，acceptance.py 须 no-commit（退出码 3），决策卡 decision=="no-commit" 且 evidence 证据轨迹记明未过的非劣维度名 retention。（出处 tasks.md:26；specs/pace-robot-maintainer/spec.md「序贯门/非劣不达不提交」） | pass | 0/4 | - |
| acc-guardrail-veto | 护栏越线一票否决：合成配对序列候选 verdict 真改进且 retention 非劣通过，但候选伪修复率 pseudo_fix_rate 每格 0.5（护栏类指标，越线即拒），acceptance.py 须 no-commit（退出码 3），决策卡 decision=="no-commit" 且 evidence 证据轨迹记护栏违规项 pseudo_fix_rate。（出处 tasks.md:26；specs/pace-robot-maintainer/spec.md「序贯门/护栏越线一票否决」；knowledge fault-gym 伪修复判定、research 稿 §6.3 护栏一票否决） | pass | 0/4 | - |
| cli-items-contract | fenix_client.py items 契约：场景内起 mock fenix（http.server，台账 JSONL 记每个请求），GET /api/evolution/items?project= 返回 fenix API 参考文档形态 {"items":[{id,project,status,has_draft,doc_source,...}]}；python3 evaluation/fenix_client.py --base-url http://127.0.0.1:18941 items --project fenix --out items_out.json 退出 0，解析出 item-1（status=pending、project=fenix），台账恰有 GET items 且零 POST。fenix_client 子命令面（items/draft/accept/reject；--base-url 全局；--out 落盘）为本场景链定义的验收基准。（出处 tasks.md:30；specs/pace-robot-maintainer/spec.md「契约/契约测试」；字段面对照 fenix-harness core/dashboard/data/evolution_items.py read_evolution_items 摘要字段） | pass | 0/4 | - |
| cli-draft-contract | fenix_client.py draft 契约：mock fenix 对 GET /api/evolution/draft?item_id=&doc=proposal 返回 {"found":true,"content":...}（真实端点形态，doc 非法 400、条目未知 404 的合法查询）；python3 evaluation/fenix_client.py --base-url http://127.0.0.1:18942 draft --item-id item-1 --doc proposal --out draft_out.json 退出 0，draft_out.json 含 found=true 且 content 含 "## Prediction" 围栏，台账 GET 草稿请求 query 含 item_id=item-1 与 doc=proposal。（出处 tasks.md:30；design.md D1 prediction 从草稿 proposal 围栏 yaml 解析、经 draft 接口取文；字段面对照 fenix-harness core/dashboard/routes/evolution_routes.py _api_evolution_draft） | pass | 0/4 | - |
| cli-accept-reject-contract | fenix_client.py accept/reject 契约：对 mock fenix 依次 accept --item-id item-1 与 reject --item-id item-2，两调用均退出 0；POST /api/evolution/accept 与 /api/evolution/reject 各恰 1 次，请求体含 item_id 字段且值分别为 item-1 / item-2（真实端点 body 必填 item_id，缺失 400）。（出处 tasks.md:30；specs/pace-robot-maintainer/spec.md「契约/契约测试」；字段面对照 fenix-harness evolution_routes.py _item_action 与 _api_evolution_accept） | pass | 0/4 | - |
| robot-empty-items | 机器人维护者空轮询：mock fenix 返回 {"items":[]}，python3 evaluation/robot_maintainer.py --base-url http://127.0.0.1:18944 --project fenix --once --eval-mode fixture --fixture-dir /tmp/pace-rm-empty/fixtures --results-dir /tmp/pace-rm-empty/results （缺省 dry-run）退出 0，不产出任何结果卡、台账有 items 轮询且零 POST。robot_maintainer 参数面（--base-url/--project/--once 单轮防轮询挂死/--live 显式生产化/--eval-mode fixture+--fixture-dir 评测替身通道/--results-dir 结果卡落点，缺省 --eval-mode batch 走 run_batch 真实批次）为本场景链定义的验收基准。（出处 tasks.md:34；specs/pace-robot-maintainer/spec.md「机器人维护者」；design.md D2 dry-run 缺省开、D4 评测走既有批次机制） | pass | 0/4 | - |
| robot-dryrun-two-pending | 机器人维护者 dry-run：mock fenix 返回 2 条 pending（均 has_draft，草稿含 ## Prediction 围栏），fixture 评测替身（--fixture-dir 下 <item_id>.json 提供 10 格配对序列，与 acceptance --pairs 同形）均为真改进；python3 evaluation/robot_maintainer.py --base-url http://127.0.0.1:18945 --project fenix --once --eval-mode fixture --fixture-dir ... --results-dir ...（缺省 dry-run）退出 0：恰产出 2 张结果卡（<results-dir>/<item_id>.json，decision=="commit"、dry_run==true、prediction.metric=="verdict" 回填），mock 收到 0 次 POST；台账应见按条目分别取草稿（query 含 item_id=item-1 与 item_id=item-2）。（出处 tasks.md:34；specs/pace-robot-maintainer/spec.md「机器人维护者/dry-run」；design.md D1/D3/D4） | pass | 0/4 | - |
| robot-live-accept | 机器人维护者 --live 按决策接受：1 条 pending（草稿含 prediction、fixture 评测真改进），python3 evaluation/robot_maintainer.py --base-url http://127.0.0.1:18946 --project fenix --live --once --eval-mode fixture --fixture-dir ... --results-dir ... 退出 0：结果卡 item-1.json decision=="commit" 且 dry_run==false，mock 恰收到 1 次 POST /api/evolution/accept，body 含 item_id 且值为 item-1。（出处 tasks.md:34；specs/pace-robot-maintainer/spec.md「机器人维护者 --live 时按决策调用 accept/reject」；design.md D2 生产化显式 --live） | pass | 0/4 | - |
| robot-live-reject | 机器人维护者 --live 按决策拒绝：1 条 pending（草稿含 prediction，fixture 评测为 ±0.3 无效应序列，序贯门 no-commit），--live 运行退出 0：mock 恰收到 1 次 POST /api/evolution/reject（body 含 item_id=item-1），结果卡 decision=="no-commit" 且 dry_run==false，零 accept 调用。（出处 tasks.md:34；specs/pace-robot-maintainer/spec.md「机器人维护者 --live 时按决策调用 accept/reject」） | pass | 0/4 | - |
| robot-unpredicted | 缺 prediction 不自动接受：1 条 pending（草稿无 ## Prediction 围栏），robot_maintainer 先以缺省 dry-run 跑一轮、再以 --live 跑一轮（同 mock、同台账）：两轮均不发 POST（共 0 次），恰产出 1 张结果卡（<results-dir>/<item_id>.json）且 status=="unpredicted"；台账应见经 draft 接口取 proposal 解析 prediction 的请求。--live 也不发 POST 是本场景硬断言（prediction 缺失一票不自动接受）。（出处 tasks.md:34；specs/pace-robot-maintainer/spec.md「机器人维护者/缺 prediction 不自动接受」；design.md D1） | pass | 0/5 | - |
| robot-unmaterialized | 草稿无法物化为补丁不自动接受：1 条 pending（草稿含 prediction）但 fixture 目录缺该条目的评测产物（fixture 模式下「评测产物缺席」即 D4「草稿无法物化为补丁臂」的黑盒替身；batch 模式对应补丁物化失败），缺省 dry-run 运行退出 0：恰 1 张结果卡 status=="unmaterialized"，0 次 POST（不自动接受）。（出处 tasks.md:34、design.md D4 草稿无法物化的条目跳过、结果卡标 unmaterialized；specs/pace-robot-maintainer/spec.md「机器人维护者」结果卡四态之 unmaterialized） | pass | 0/4 | - |
| results-readme-schema | 结果卡 schema 文档：evaluation/results/README.md 存在，且说明结果卡 schema 四态关键词 prediction / verified / unpredicted / unmaterialized（含 prediction 回填与异常态标注语义）。（出处 tasks.md:36；design.md D3 结果卡 JSON 落 evaluation/results/<item_id>.json、proposal.md 结果卡含 prediction 回填） | pass | 0/2 | - |
| docs-protocol-section | 协议文档 §5.5：docs/help/guides/ablation-protocol.md 新增「序贯接受规则与机器人维护者运行说明」小节，含关键词：序贯接受规则与机器人维护者（标题）、5.5（节号）、e-process、非劣（非劣性）、护栏（一票否决）、dry-run、--live、结果卡。中文原文档即可（docs/help 无双语层要求）。declared_display 声明：author-l2-greenfield-requirement-cards 为 design.md 依赖清单中的依赖 SPEC 标识符（L2 绿地需求卡人工任务源），非本 SPEC 交付的可交互 UI 元素——本 SPEC 交付物为纯 CLI 工具与文档，无 web 页面，无交互场景可出。（出处 tasks.md:39；design.md Context 依赖行、docs impact ablation-protocol.md） | pass | 0/2 | - |

## 本轮场景集变更

场景集与持久化集一致，无变更。

