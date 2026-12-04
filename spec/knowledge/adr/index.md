# ADR 索引

| 编号 | 状态 | 摘要 |
| --- | --- | --- |
| [ADR-001](ADR-001-surgeon-patient-separation.md) | accepted | 消融实验采用外科医生/患者物理分离架构：患者只读沙箱 + 外科医生臂施加 + 判定器只读产物 |
| [ADR-002](ADR-002-preregistered-significance-rule.md) | accepted | 消融显著性预注册判定：主指标差 ≥2 分且 bootstrap 95% CI 不跨零为显著，否则降级 fast-track 证据 |
| [ADR-003](ADR-003-blackbox-cli-contract-regression.md) | accepted | 评测工具回归防线采用黑盒 CLI 契约测试形态：subprocess 锁退出码/stderr/stdout，禁触真实重放与 SWE-bench 路径 |
