# Fenix Project State
# ====================
# fixture（SPEC derive-autonomy-level-metric，design Risks：STATE 字段改名 →
# fixture 契约——status/error/frozen/frozen_until 键名钉死，改名即用例失败）。
# 5 个 SPEC 覆盖判定表全分支：
#   a1-spec      完成类终态、零非 approve 触点（manual 模式 → A1）
#   a2-spec      完成类终态、零触点（auto 模式 → A2，autonomous_completion 证据）
#   a0-spec      告警处置 + 冻结类告警（解冻代理）+ 裁决 3 类非 approve 触点 → A0
#   wip-spec     非终态 → 不派生（not_terminal）
#   cancel-spec  非完成类终态 → 不派生（not_completed）

### a1-spec
- status: pushed
- error: null
- frozen: False
- frozen_until: null

### a2-spec
- status: pushed
- error: null
- frozen: False
- frozen_until: null

### a0-spec
- status: pushed
- error: blocked_stuck 处置后恢复
- frozen: False
- frozen_until: null

### wip-spec
- status: implementing
- error: null
- frozen: False
- frozen_until: null

### cancel-spec
- status: cancelled
- error: null
- frozen: False
- frozen_until: null
