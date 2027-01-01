## ADDED Requirements

### Requirement: 子进程环境自洽
裸 agent 子进程 env SHALL 含 IS_SANDBOX=1，不依赖父进程环境。

#### Scenario: 无父变量
- **WHEN** 父 env 无 IS_SANDBOX 时构造子进程 env
- **THEN** 返回 env 含 IS_SANDBOX=1
