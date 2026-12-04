# ADR-003：评测工具回归防线采用黑盒 CLI 契约测试形态

date: 2026-12-05
status: accepted

## Context

evaluation/*.py 五个工具是消融评测基架的零件，其对外契约（CLI 参数、退出码
约定 0/3/1/2、stdout 输出形态、容错语义）此前只靠 README 文字与开发轮记忆
承载，无机器可执行的回归防线。同时 fenixd code-fix 车道 D5 回归门要求
verify.yaml 存在 regression 段（缺段 fail-closed），而项目根此前无任何测试
体系，两条规则互斥导致自动修复能力停摆。补建防线时须选定其形态与边界。

## Decision

回归防线定为黑盒 CLI 契约测试：subprocess 驱动
`python3 evaluation/<tool>.py ...`，断言退出码 / stderr 关键词 / stdout
产物；不做白盒 import 级单测，不追求覆盖率指标。被测面以代码与 README
现状为准，测试与实现冲突时以实现为准修订测试，禁止反向改工具凑测试。
防线只触达轻路径（自检模式、参数校验、清单输出、夹具级数据流）：真实
重放、SWE-bench 真实执行、患者沙箱真构建一律禁触，不写需网络用例，整套件
墙钟 <60s。

## Consequences

- 实现轮与 code-fix 自动修复批可自由重构工具内部结构而不误伤回归防线；
  防线锁定的是跨模块协议——退出码约定是重放判定链与消融协议的对外契约。
- 代价：内部函数逻辑无白盒覆盖；真实重放 / SWE-bench / 沙箱构建路径在
  回归防线之外，仍靠消融矩阵实验资源自证；覆盖扩张须另立 SPEC。
- 套件一键产出 JUnit XML（pytest --junit-xml），verify.yaml regression 段
  由此获得真实命令，code-fix D5 门解除 fail-closed。
