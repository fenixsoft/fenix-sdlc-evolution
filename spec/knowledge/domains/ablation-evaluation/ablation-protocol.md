# 消融实验协议
<!-- knowledge: capability=ablation-protocol rev=1
     sources=spec/changes/build-ablation-eval-harness -->

消融实验的横切纪律：尺子原则、外科医生/患者分离、卫生条件、失败语义与
分期，约束后续所有消融类 SPEC 的实验设计与结论解释。

## 规则

- 尺子原则：判定尺必须外在于消融臂、构造上无污染。Path 2 的尺 = 归档
  verification-report.md 冻结场景集；Path 1 的尺 = SWE-bench 官方判定语义。
  不为实验自建定制尺。
- 外科医生 / 患者分离：患者 = 历史 base 检出的隔离 worktree 沙箱；外科
  医生 = 当前框架检出（commit 钉扎进运行清单）+ 臂补丁/配置覆盖。外科医生
  不写框架主树，患者树只读。
- 卫生条件：每格（任务×臂）一次运行；infra 层失败（网络/配额/环境装配）
  允许替换重跑一次并记入运行清单；外科医生 commit、臂定义、配置、模型
  路由在实验前冻结进 runs/manifest；沙箱运行带臂标签，禁止跨臂挑优；
  沙箱 config.yaml 的 sha256 记录进运行记录以固化配置。
- 失败语义：重放判定不过（退出码 3）是有效信号（重放保真度数据），不是
  基架失败；基架失败的定义 = 运行记录缺失、判定器无法产出结果、或沙箱
  构建不完整。
- 分期：评测基架只交付机制与冒烟（4 格：2 条 Path 2 重放 + 2 条 Path 1
  任务，报告落 `evaluation/smoke_report.md`）；完整消融矩阵（6 臂 × 60
  任务）与黄金标尺外部验收套件均属后续 SPEC，完整矩阵需预算决策。
- 协议文档 `docs/help/guides/ablation-protocol.md` 与实现同步定稿维护，
  目录/命令/字段名以实现为准。
- 已知局限须随报告诚实声明（冒烟格数少、单项目单仓、标尺集不完整）。

## 代码锚点

- 主实现：`docs/help/guides/ablation-protocol.md`（协议定稿）；
  `evaluation/smoke_report.md`（冒烟报告）、`evaluation/arms/arms.yaml`
  （臂清单）、`evaluation/README.md`（模块用法/退出码/臂表）
- 单源符号：无单一代码符号（协议由各模块共同实现，见域内其它能力页）
- 消费方：全部消融类后续 SPEC 的实验设计与结论解释
- 守卫测试：SPEC 验收场景（spec/changes/build-ablation-eval-harness/specs.md
  场景 8）与验证链 smoke/协议相关场景（同目录 verification-report.md）

## 溯源

- 2026-12-04 build-ablation-eval-harness（spec/changes/build-ablation-eval-harness/） — 新建：尺子原则、卫生条件操作化、失败语义与分期定稿；协议文档自讨论稿与实现同步
