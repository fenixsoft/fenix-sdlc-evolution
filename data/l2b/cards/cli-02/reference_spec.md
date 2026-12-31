# 文本计数命令行 参考规格（金标对照）

> 供金标对照使用：本卡各 REQ 的规范化 SPEC 形态。盲解 / 实现产物可与此对照评分。

## ADDED Requirements

### Requirement: REQ-1
默认（无选项）对文件输出 `行数 词数 字节数` 三个整数（空格分隔，单词按空白切分，字节数按 UTF-8 编码）。

#### Scenario: REQ-1 验收
- **WHEN** 按 REQ-1 描述触发对应行为
- **THEN** 三列口径与内容一致。

### Requirement: REQ-2
-l 只出行数、-w 只出词数、-c 只出字节数；组合 `-lw` 输出两列（先 l 后 w）。

#### Scenario: REQ-2 验收
- **WHEN** 按 REQ-2 描述触发对应行为
- **THEN** 单选项与组合选项列裁剪正确。

### Requirement: REQ-3
FILE 不存在时退出码 2 且 stderr 非空；FILE 缺省时从 stdin 读取，计数口径与文件一致。

#### Scenario: REQ-3 验收
- **WHEN** 按 REQ-3 描述触发对应行为
- **THEN** 缺文件报 rc=2；stdin 管道可用。
