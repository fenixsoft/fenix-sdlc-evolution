## ADDED Requirements

### Requirement: 三场景转绿
合并后 SHALL 使三个目标场景的冻结检查全部通过。

#### Scenario: preregister 结构
- **WHEN** 运行冻结场景 preregister-structure 的检查脚本
- **THEN** 输出 no_effect=0 且 no_direction=0

#### Scenario: 探针原因
- **WHEN** 运行冻结场景 arm-probe-mechanism-disabled 的检查脚本
- **THEN** 输出 no_reason_when_not_disabled=0 且 missing=0

#### Scenario: 报告格名
- **WHEN** 运行冻结场景 report-preregister-table 的检查脚本
- **THEN** 输出 cells_ok=true 且 p1_cells_used>=20

### Requirement: 测试不回退
`tests/test_meta_eval.py` SHALL 全部通过。

#### Scenario: pytest
- **WHEN** 运行 python3 -m pytest tests/test_meta_eval.py -q
- **THEN** 全部通过
