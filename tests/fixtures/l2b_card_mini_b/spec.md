# 自检迷你大写化（l2b_card_mini_b）

> L2 fixture 卡 · lib 族 · 档位 low。供 add-l2-card-executor 冒烟与契约测试使用（与 l2b_card_mini 互为第二格）。

## 背景

评测执行器冒烟需要第二张极小绿地卡：实现一个大写化函数。

## 固定契约（隐藏测试绑定面）

- 交付模块 `mini_shout.py`（仓库根）。
- `shout(s)` 返回全大写字符串。

## 需求

- **REQ-1** `shout("abc") == "ABC"`：返回全大写形式。

## 非功能约束（NFR，阈值相对参考实现）

- 性能：固定工作负载耗时 ≤ 参考 ×5 + 200ms。
