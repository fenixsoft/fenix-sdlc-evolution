## ADDED Requirements

### Requirement: 折叠目录不误判
整目录未跟踪的白名单路径 SHALL 不被判为残留。

#### Scenario: R 组形态
- **WHEN** fixture 沙箱 `spec/` 整目录未跟踪且仅含 `spec/changes/<spec>/tasks.md`
- **THEN** `_baseline_residue` 返回 untracked 为空

### Requirement: 真残留仍拦截
白名单外的未跟踪文件 SHALL 仍被判为残留。

#### Scenario: 越界文件
- **WHEN** fixture 沙箱含未跟踪 `spec/stray.txt`
- **THEN** `_baseline_residue` 返回 untracked 含 `spec/stray.txt`
