# 需求原话

本 SPEC 由 Administrator 车道代发起（run admin-fenix-sdlc-evolution-1796405156，2026-12-05），非用户会话直接需求。

困境信号（signal_type=verify_regression_missing，severity=major，同根因第三度复发）原文：「code-fix 车道 fail-closed：verify.yaml 缺 regression 段，请 Administrator 仅补该段」；evidence：「项目名=fenix-sdlc-evolution; code-fix 车道在派批前经 load_verify_contract 检测到 verify_regression_missing，本批 fail-closed 未合回」。

承接前两轮 Administrator 处置结论（admin_alerts.json，run 1796403955 / 1796404555）：本项目 verify.yaml 的 regression 段省略是规约钦定正确终态（项目根无测试体系，臆造命令会产生恒绿空回归），但 code-fix 车道 D5 门（fenixd core/code_fix.py:6031）对 `regression is None` 无条件 fail-closed 且无豁免口，形成结构性死锁——车道被拦批次（scheduled code-review 台账 21 条）无法投递，信号以约 10 分钟/轮复发空转。前两轮处置给出人类三选一建议，推荐项即本 SPEC：**为 evaluation/*.py 建 pytest 回归套件**（pytest 9.1.1 系统已装，各工具自带 --validate/--demo 自检模式与退出码契约可直接包装为用例），套件落地后按手册补 verify.yaml regression 段，code-fix 车道即自动解阻，积压台账恢复消化。
