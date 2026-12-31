# 列表分页查询接口 参考规格（金标对照）

> 供金标对照使用：本卡各 REQ 的规范化 SPEC 形态。盲解 / 实现产物可与此对照评分。

## ADDED Requirements

### Requirement: REQ-1
status 过滤：query.status 在场时只保留 `row["status"] == status` 的行；缺省不过滤。

#### Scenario: REQ-1 验收
- **WHEN** 按 REQ-1 描述触发对应行为
- **THEN** 过滤结果与 status 精确匹配。

### Requirement: REQ-2
排序：sort 形如 `"field"`（升序）或 `"-field"`（降序），按该字段值排序；缺省保持输入序。

#### Scenario: REQ-2 验收
- **WHEN** 按 REQ-2 描述触发对应行为
- **THEN** 升降序排序正确，缺省保序。

### Requirement: REQ-3
分页：page 从 1 起，越界页返回空 rows；page <1 按 1 处理。

#### Scenario: REQ-3 验收
- **WHEN** 按 REQ-3 描述触发对应行为
- **THEN** 页码切片正确，越界空，非法页归一。

### Requirement: REQ-4
投影：返回行永远剔除下划线开头的内部键；query.fields 为键列表时只保留这些键（存在的才带）。

#### Scenario: REQ-4 验收
- **WHEN** 按 REQ-4 描述触发对应行为
- **THEN** 内部键被剔除，fields 白名单投影生效。

### Requirement: REQ-5
元信息：total 为过滤后总数；pages 为 ceil(total/page_size)，total=0 时 pages=0；返回中的 page 为实际生效页码。

#### Scenario: REQ-5 验收
- **WHEN** 按 REQ-5 描述触发对应行为
- **THEN** 元信息四字段口径正确。

### Requirement: REQ-6
page_size 非 int、≤0 或 >200 抛 `ValidationError("invalid_page_size")（缺省 20）。

#### Scenario: REQ-6 验收
- **WHEN** 按 REQ-6 描述触发对应行为
- **THEN** 非法 page_size 报 invalid_page_size。
