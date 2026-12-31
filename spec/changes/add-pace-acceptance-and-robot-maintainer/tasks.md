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
- path: docs/help/guides/ablation-protocol.md
  kind: modify
```

## 1. 接受规则库

- [ ] 1.1 `acceptance.py`：配对 e-process（testing-by-betting）、非劣性、护栏、证据轨迹；`tests/test_acceptance.py` 合成序列两结局

## 2. fenix 客户端

- [ ] 2.1 `fenix_client.py`：items / draft / accept / reject 四个调用，按 API 参考文档字段；`tests/test_fenix_client.py` 对 mock server

## 3. 机器人维护者

- [ ] 3.1 `robot_maintainer.py`：轮询 → 过滤 pending + prediction → dev 子集评测 → acceptance → dry-run 结果卡；`--live` 发 POST
- [ ] 3.2 `evaluation/results/README.md` 结果卡 schema（含 prediction / verified / unpredicted）

## 4. 文档

- [ ] 4.1 协议 §6.3 接受规则与机器人维护者运行说明
