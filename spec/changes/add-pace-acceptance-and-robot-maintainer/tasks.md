# Tasks: add-pace-acceptance-and-robot-maintainer — 序贯接受规则与机器人维护者

## Deliverables

```yaml
- path: evaluation/acceptance.py
  kind: new
- path: evaluation/fenix_client.py
  kind: new
- path: evaluation/robot_maintainer.py
  kind: new
- path: evaluation/results/README.md
  kind: new
- path: tests/test_acceptance.py
  kind: new
- path: tests/test_fenix_client.py
  kind: new
- path: tests/test_robot_maintainer.py
  kind: new
- path: docs/help/guides/ablation-protocol.md
  kind: modify
```

## 1. 接受规则库

- [x] 1.1 `acceptance.py`：配对 e-process（testing-by-betting）、非劣性、护栏、证据轨迹；`tests/test_acceptance.py` 合成序列两结局

## 2. fenix 客户端

- [x] 2.1 `fenix_client.py`：items / draft / accept / reject 四个调用，按 API 参考文档字段；`tests/test_fenix_client.py` 对 mock server

## 3. 机器人维护者

- [x] 3.1 `robot_maintainer.py`：轮询 → 过滤 pending + prediction → dev 子集评测 → acceptance → dry-run 结果卡；`--live` 发 POST；`tests/test_robot_maintainer.py` 对 mock fenix 覆盖 dry-run（0 次 POST）与缺 prediction 条目（不发 POST）
- [x] 3.2 `evaluation/results/README.md` 结果卡 schema（含 prediction / verified / unpredicted / unmaterialized）

## 4. 文档

- [x] 4.1 `docs/help/guides/ablation-protocol.md` §5 下新增 §5.5「序贯接受规则与机器人维护者运行说明」（e-process 门、非劣性、护栏一票否决、dry-run / `--live` 运行法与结果卡；经 `/fenix-docs` 写作入口修订）
