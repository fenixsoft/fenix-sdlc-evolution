# ADR 索引

| 编号 | 状态 | 摘要 |
| --- | --- | --- |
| [ADR-001](ADR-001-surgeon-patient-separation.md) | accepted | 消融实验采用外科医生/患者物理分离架构：患者只读沙箱 + 外科医生臂施加 + 判定器只读产物 |
| [ADR-002](ADR-002-preregistered-significance-rule.md) | accepted | 消融显著性预注册判定：主指标差 ≥2 分且 bootstrap 95% CI 不跨零为显著，否则降级 fast-track 证据 |
| [ADR-003](ADR-003-blackbox-cli-contract-regression.md) | accepted | 评测工具回归防线采用黑盒 CLI 契约测试形态：subprocess 锁退出码/stderr/stdout，禁触真实重放与 SWE-bench 路径 |
| [ADR-004](ADR-004-metrics-v3-output-discipline.md) | accepted | 度量 v3 输出纪律：结果层一律连续量分布、缺口输出 null 禁 0 伪装、产品层/诊断层 schema 占位由后续 SPEC 分期接通 |
| [ADR-005](ADR-005-fault-injection-channel.md) | accepted | 扰动注入通道选型：API 层经本地 HTTP 代理、工具层经 PATH 影子 shim 注入，不改患者源码，每类扰动必须可验证触发 |
| [ADR-006](ADR-006-fault-runs-isolation.md) | accepted | 扰动运行记录隔离落盘 evaluation/faults/runs/，不写入被聚合器与作废工具全量 glob 消费的共享 evaluation/runs/ |
| [ADR-007](ADR-007-autonomy-touchpoint-dual-caliber.md) | accepted | 自主触点双口径并存：autonomy_level 触点含审批、autonomous_completion_rate 不含审批，实现不得静默统一 |
| [ADR-008](ADR-008-external-control-arm-isolation.md) | accepted | 外部对照臂与 fenix 机制隔离：裸臂执行不经 daemon、不写 .fenix/，判定器写入豁免且冻结尺通道与重放统一 |
| [ADR-009](ADR-009-monthly-replay-alert-contract.md) | accepted | 月度回放告警契约与批次收录通道：alert.json 六键为稳定契约，批次经 report_index 目录发现自动收录，观测面不感知 replay 语义 |
| [ADR-010](ADR-010-task-ingestion-candidate-boundary.md) | accepted | 评测任务摄入只产 L1 候选、入集走人工审阅；外部 fenixd 检出只读，评测任务内容不落 spec/knowledge/ 与 _inbox/（污染防火墙） |
| [ADR-011](ADR-011-canary-set-content-firewall.md) | accepted | 金丝雀集形态防火墙：set.json 入库只存 ID 与哈希及轮换元数据，任务内容留在池 manifest 不进金丝雀面 |
| [ADR-012](ADR-012-release-gate-report-location.md) | accepted | 发布门报告落 evaluation/reports/gate/<批次>/ 不入共享 runs/；schema 固定 12 必填键，观测面目录发现取最新门批次 |
| [ADR-013](ADR-013-mlflow-local-tracking-store.md) | accepted | 评测运行库选 MLflow 本地 sqlite 存储：幂等以 record run_id 作 tag 承载（服务端 run_id 不可指定）、默认 URI 锚仓库根、写入 fail-open 且进程内串行化 |
| [ADR-014](ADR-014-l2-exec-chain-no-llm-pollution.md) | accepted | L2 卡执行链路防 LLM 污染：准备端四件套由卡确定性生成、判定端只用隐藏/NFR 测试不读 fenix 自述 |
| [ADR-015](ADR-015-bare-dispatch-core-reuse-boundary.md) | accepted | 裸 agent 分发核心函数级复用：cmd_bare 入口只服务患者重放语义，非患者任务层接 bare 臂走函数级 import，记录 schema 与 fenix 臂一致 |
| [ADR-016](ADR-016-context-proxy-validation-caliber.md) | accepted | 上下文扰动层代理验证口径：B 代理预注册方向显著移动且 token 方向为正即 proxy_validated，AX 列回填前结论一律降标注「仅 B+token 口径」 |
| [ADR-017](ADR-017-integration-runner-degradation-without-stubs.md) | accepted | 集成运行器缺席容忍：层失败或依赖缺席不阻断、显式标注 layer_error / skipped / null 占位，禁止为缺席依赖造桩 |
| [ADR-018](ADR-018-evaluation-llm-provider-injection-seam.md) | accepted | evaluation LLM 调用统一经 provider 注入缝（--judge-stub 离线桩 / --provider-cmd 生产缝），工具不内嵌 SDK，tests 全桩不触网络 |
| [ADR-019](ADR-019-robot-maintainer-zero-core-coupling.md) | accepted | 机器人维护者零核心耦合：对 fenix 只走既有 HTTP 接口、prediction 从草稿 `## Prediction` 围栏解析、写操作 dry-run 缺省显式 --live |
| [ADR-020](ADR-020-robot-maintainer-reuse-arm-batch.md) | accepted | 机器人维护者候选评测复用既有臂与批次机制：草稿物化为补丁臂（robot_arms.yaml）经 run_batch --plan 配对执行，不新建运行器，无法物化标 unmaterialized |
| [ADR-021](ADR-021-l2-nfr-scan-exclusion-injection.md) | accepted | L2 NFR 扫描排除集经 L2B_NFR_EXCLUDE_DIRS 环境变量由判定侧单源注入，评测卡内容不动；判定启动前摘悬空软链双保险 |
