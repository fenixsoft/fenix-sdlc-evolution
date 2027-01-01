## ADDED Requirements

### Requirement: 运行时目录不入 NFR 扫描
judge_workspace 跑 nfr_tests 时 SHALL 排除工作区内的 .fenix/.claude/node_modules/.git 目录。

#### Scenario: 悬空软链
- **WHEN** fixture 工作区含 .fenix/__init__.py → 不存在路径 的软链 +合规 impl.py
- **THEN** nfr_tests rc=0 且 impl_files 仅含 impl.py

### Requirement: bare 与 fenix 同口径
两臂判定路径 SHALL 使用同一排除集。

#### Scenario: 同口径
- **WHEN** 对同一 fixture 分别以 fenix/bare 臂路径调用 judge_workspace
- **THEN** 排除集一致
