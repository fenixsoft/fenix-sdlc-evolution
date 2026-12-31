# 待办任务命令行 参考规格（金标对照）

> 供金标对照使用：本卡各 REQ 的规范化 SPEC 形态。盲解 / 实现产物可与此对照评分。

## ADDED Requirements

### Requirement: REQ-1
add：新增任务返回/输出新 id，id 从 1 起且单调递增（取历史 max+1，删除不复用）；prio 缺省 mid。

#### Scenario: REQ-1 验收
- **WHEN** 按 REQ-1 描述触发对应行为
- **THEN** id 规则与缺省优先级正确。

### Requirement: REQ-2
list：默认只列未完成任务，按优先级序（high>mid>low）再按 id 升序；行格式如 contract。

#### Scenario: REQ-2 验收
- **WHEN** 按 REQ-2 描述触发对应行为
- **THEN** list 过滤与排序口径正确。

### Requirement: REQ-3
done <id>：置完成态；list --all 包含已完成且行尾带 ` [done]`；done 不存在的 id 退出码 2。

#### Scenario: REQ-3 验收
- **WHEN** 按 REQ-3 描述触发对应行为
- **THEN** done 状态、--all 展示与坏 id 报错正确。

### Requirement: REQ-4
rm <id>：删除任务；对不存在 id 退出码 2。

#### Scenario: REQ-4 验收
- **WHEN** 按 REQ-4 描述触发对应行为
- **THEN** rm 生效且坏 id 报错。

### Requirement: REQ-5
search 关键词：对 text 做大小写不敏感子串匹配并按 list 口径输出。

#### Scenario: REQ-5 验收
- **WHEN** 按 REQ-5 描述触发对应行为
- **THEN** 大小写不敏感检索命中。

### Requirement: REQ-6
持久化：--file 指定 JSON；同一文件跨进程调用数据保留、seq 不回退。

#### Scenario: REQ-6 验收
- **WHEN** 按 REQ-6 描述触发对应行为
- **THEN** 跨调用持久且 seq 不回退。

### Requirement: REQ-7
标签：add -t TAG 可重复传（多标签）；list --by-tag TAG 只列含该标签任务。

#### Scenario: REQ-7 验收
- **WHEN** 按 REQ-7 描述触发对应行为
- **THEN** 多标签写入与按标签过滤正确。

### Requirement: REQ-8
退出码约定：成功 0；未知子命令、缺参数、坏 id 均 2 且 stderr 非空。

#### Scenario: REQ-8 验收
- **WHEN** 按 REQ-8 描述触发对应行为
- **THEN** 三类错误都以 rc=2 + stderr 报告。

### Requirement: REQ-9
stats：输出一行 `total=<n> open=<n> done=<n>`。

#### Scenario: REQ-9 验收
- **WHEN** 按 REQ-9 描述触发对应行为
- **THEN** stats 三个计数口径正确。
