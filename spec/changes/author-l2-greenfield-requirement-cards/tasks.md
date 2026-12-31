# Tasks: author-l2-greenfield-requirement-cards — L2 绿地需求卡与隐藏测试

## Deliverables

```yaml
- path: data/l2b/l2b_manifest.json
  kind: new
- path: evaluation/l2b_validate.py
  kind: new
- path: evaluation/reports/l2b_authoring/l2b_authoring_report.md
  kind: new
- path: tests/test_l2b_validate.py
  kind: new
- path: docs/help/guides/ablation-protocol.md
  kind: modify
- path: data/l2b/cards/web-01/spec.md
  kind: new
- path: data/l2b/cards/web-01/hidden_tests.py
  kind: new
- path: data/l2b/cards/web-01/nfr_tests.py
  kind: new
- path: data/l2b/cards/web-01/reference.tar
  kind: new
- path: data/l2b/cards/web-01/card.yaml
  kind: new
- path: data/l2b/cards/web-01/reference_spec.md
  kind: new
- path: data/l2b/cards/web-02/spec.md
  kind: new
- path: data/l2b/cards/web-02/hidden_tests.py
  kind: new
- path: data/l2b/cards/web-02/nfr_tests.py
  kind: new
- path: data/l2b/cards/web-02/reference.tar
  kind: new
- path: data/l2b/cards/web-02/card.yaml
  kind: new
- path: data/l2b/cards/web-02/reference_spec.md
  kind: new
- path: data/l2b/cards/web-03/spec.md
  kind: new
- path: data/l2b/cards/web-03/hidden_tests.py
  kind: new
- path: data/l2b/cards/web-03/nfr_tests.py
  kind: new
- path: data/l2b/cards/web-03/reference.tar
  kind: new
- path: data/l2b/cards/web-03/card.yaml
  kind: new
- path: data/l2b/cards/web-03/reference_spec.md
  kind: new
- path: data/l2b/cards/web-04/spec.md
  kind: new
- path: data/l2b/cards/web-04/hidden_tests.py
  kind: new
- path: data/l2b/cards/web-04/nfr_tests.py
  kind: new
- path: data/l2b/cards/web-04/reference.tar
  kind: new
- path: data/l2b/cards/web-04/card.yaml
  kind: new
- path: data/l2b/cards/web-04/reference_spec.md
  kind: new
- path: data/l2b/cards/web-05/spec.md
  kind: new
- path: data/l2b/cards/web-05/hidden_tests.py
  kind: new
- path: data/l2b/cards/web-05/nfr_tests.py
  kind: new
- path: data/l2b/cards/web-05/reference.tar
  kind: new
- path: data/l2b/cards/web-05/card.yaml
  kind: new
- path: data/l2b/cards/web-05/reference_spec.md
  kind: new
- path: data/l2b/cards/api-01/spec.md
  kind: new
- path: data/l2b/cards/api-01/hidden_tests.py
  kind: new
- path: data/l2b/cards/api-01/nfr_tests.py
  kind: new
- path: data/l2b/cards/api-01/reference.tar
  kind: new
- path: data/l2b/cards/api-01/card.yaml
  kind: new
- path: data/l2b/cards/api-01/reference_spec.md
  kind: new
- path: data/l2b/cards/api-02/spec.md
  kind: new
- path: data/l2b/cards/api-02/hidden_tests.py
  kind: new
- path: data/l2b/cards/api-02/nfr_tests.py
  kind: new
- path: data/l2b/cards/api-02/reference.tar
  kind: new
- path: data/l2b/cards/api-02/card.yaml
  kind: new
- path: data/l2b/cards/api-02/reference_spec.md
  kind: new
- path: data/l2b/cards/api-03/spec.md
  kind: new
- path: data/l2b/cards/api-03/hidden_tests.py
  kind: new
- path: data/l2b/cards/api-03/nfr_tests.py
  kind: new
- path: data/l2b/cards/api-03/reference.tar
  kind: new
- path: data/l2b/cards/api-03/card.yaml
  kind: new
- path: data/l2b/cards/api-03/reference_spec.md
  kind: new
- path: data/l2b/cards/api-04/spec.md
  kind: new
- path: data/l2b/cards/api-04/hidden_tests.py
  kind: new
- path: data/l2b/cards/api-04/nfr_tests.py
  kind: new
- path: data/l2b/cards/api-04/reference.tar
  kind: new
- path: data/l2b/cards/api-04/card.yaml
  kind: new
- path: data/l2b/cards/api-04/reference_spec.md
  kind: new
- path: data/l2b/cards/api-05/spec.md
  kind: new
- path: data/l2b/cards/api-05/hidden_tests.py
  kind: new
- path: data/l2b/cards/api-05/nfr_tests.py
  kind: new
- path: data/l2b/cards/api-05/reference.tar
  kind: new
- path: data/l2b/cards/api-05/card.yaml
  kind: new
- path: data/l2b/cards/api-05/reference_spec.md
  kind: new
- path: data/l2b/cards/cli-01/spec.md
  kind: new
- path: data/l2b/cards/cli-01/hidden_tests.py
  kind: new
- path: data/l2b/cards/cli-01/nfr_tests.py
  kind: new
- path: data/l2b/cards/cli-01/reference.tar
  kind: new
- path: data/l2b/cards/cli-01/card.yaml
  kind: new
- path: data/l2b/cards/cli-01/reference_spec.md
  kind: new
- path: data/l2b/cards/cli-02/spec.md
  kind: new
- path: data/l2b/cards/cli-02/hidden_tests.py
  kind: new
- path: data/l2b/cards/cli-02/nfr_tests.py
  kind: new
- path: data/l2b/cards/cli-02/reference.tar
  kind: new
- path: data/l2b/cards/cli-02/card.yaml
  kind: new
- path: data/l2b/cards/cli-02/reference_spec.md
  kind: new
- path: data/l2b/cards/cli-03/spec.md
  kind: new
- path: data/l2b/cards/cli-03/hidden_tests.py
  kind: new
- path: data/l2b/cards/cli-03/nfr_tests.py
  kind: new
- path: data/l2b/cards/cli-03/reference.tar
  kind: new
- path: data/l2b/cards/cli-03/card.yaml
  kind: new
- path: data/l2b/cards/cli-03/reference_spec.md
  kind: new
- path: data/l2b/cards/cli-04/spec.md
  kind: new
- path: data/l2b/cards/cli-04/hidden_tests.py
  kind: new
- path: data/l2b/cards/cli-04/nfr_tests.py
  kind: new
- path: data/l2b/cards/cli-04/reference.tar
  kind: new
- path: data/l2b/cards/cli-04/card.yaml
  kind: new
- path: data/l2b/cards/cli-04/reference_spec.md
  kind: new
- path: data/l2b/cards/cli-05/spec.md
  kind: new
- path: data/l2b/cards/cli-05/hidden_tests.py
  kind: new
- path: data/l2b/cards/cli-05/nfr_tests.py
  kind: new
- path: data/l2b/cards/cli-05/reference.tar
  kind: new
- path: data/l2b/cards/cli-05/card.yaml
  kind: new
- path: data/l2b/cards/cli-05/reference_spec.md
  kind: new
- path: data/l2b/cards/lib-01/spec.md
  kind: new
- path: data/l2b/cards/lib-01/hidden_tests.py
  kind: new
- path: data/l2b/cards/lib-01/nfr_tests.py
  kind: new
- path: data/l2b/cards/lib-01/reference.tar
  kind: new
- path: data/l2b/cards/lib-01/card.yaml
  kind: new
- path: data/l2b/cards/lib-01/reference_spec.md
  kind: new
- path: data/l2b/cards/lib-02/spec.md
  kind: new
- path: data/l2b/cards/lib-02/hidden_tests.py
  kind: new
- path: data/l2b/cards/lib-02/nfr_tests.py
  kind: new
- path: data/l2b/cards/lib-02/reference.tar
  kind: new
- path: data/l2b/cards/lib-02/card.yaml
  kind: new
- path: data/l2b/cards/lib-02/reference_spec.md
  kind: new
- path: data/l2b/cards/lib-03/spec.md
  kind: new
- path: data/l2b/cards/lib-03/hidden_tests.py
  kind: new
- path: data/l2b/cards/lib-03/nfr_tests.py
  kind: new
- path: data/l2b/cards/lib-03/reference.tar
  kind: new
- path: data/l2b/cards/lib-03/card.yaml
  kind: new
- path: data/l2b/cards/lib-03/reference_spec.md
  kind: new
- path: data/l2b/cards/lib-04/spec.md
  kind: new
- path: data/l2b/cards/lib-04/hidden_tests.py
  kind: new
- path: data/l2b/cards/lib-04/nfr_tests.py
  kind: new
- path: data/l2b/cards/lib-04/reference.tar
  kind: new
- path: data/l2b/cards/lib-04/card.yaml
  kind: new
- path: data/l2b/cards/lib-04/reference_spec.md
  kind: new
- path: data/l2b/cards/lib-05/spec.md
  kind: new
- path: data/l2b/cards/lib-05/hidden_tests.py
  kind: new
- path: data/l2b/cards/lib-05/nfr_tests.py
  kind: new
- path: data/l2b/cards/lib-05/reference.tar
  kind: new
- path: data/l2b/cards/lib-05/card.yaml
  kind: new
- path: data/l2b/cards/lib-05/reference_spec.md
  kind: new
- path: data/l2b/cards/migration-01/spec.md
  kind: new
- path: data/l2b/cards/migration-01/hidden_tests.py
  kind: new
- path: data/l2b/cards/migration-01/nfr_tests.py
  kind: new
- path: data/l2b/cards/migration-01/reference.tar
  kind: new
- path: data/l2b/cards/migration-01/card.yaml
  kind: new
- path: data/l2b/cards/migration-01/reference_spec.md
  kind: new
- path: data/l2b/cards/migration-02/spec.md
  kind: new
- path: data/l2b/cards/migration-02/hidden_tests.py
  kind: new
- path: data/l2b/cards/migration-02/nfr_tests.py
  kind: new
- path: data/l2b/cards/migration-02/reference.tar
  kind: new
- path: data/l2b/cards/migration-02/card.yaml
  kind: new
- path: data/l2b/cards/migration-02/reference_spec.md
  kind: new
- path: data/l2b/cards/migration-03/spec.md
  kind: new
- path: data/l2b/cards/migration-03/hidden_tests.py
  kind: new
- path: data/l2b/cards/migration-03/nfr_tests.py
  kind: new
- path: data/l2b/cards/migration-03/reference.tar
  kind: new
- path: data/l2b/cards/migration-03/card.yaml
  kind: new
- path: data/l2b/cards/migration-03/reference_spec.md
  kind: new
- path: data/l2b/cards/migration-04/spec.md
  kind: new
- path: data/l2b/cards/migration-04/hidden_tests.py
  kind: new
- path: data/l2b/cards/migration-04/nfr_tests.py
  kind: new
- path: data/l2b/cards/migration-04/reference.tar
  kind: new
- path: data/l2b/cards/migration-04/card.yaml
  kind: new
- path: data/l2b/cards/migration-04/reference_spec.md
  kind: new
- path: data/l2b/cards/migration-05/spec.md
  kind: new
- path: data/l2b/cards/migration-05/hidden_tests.py
  kind: new
- path: data/l2b/cards/migration-05/nfr_tests.py
  kind: new
- path: data/l2b/cards/migration-05/reference.tar
  kind: new
- path: data/l2b/cards/migration-05/card.yaml
  kind: new
- path: data/l2b/cards/migration-05/reference_spec.md
  kind: new
- path: data/l2b/cards/cross-01/spec.md
  kind: new
- path: data/l2b/cards/cross-01/hidden_tests.py
  kind: new
- path: data/l2b/cards/cross-01/nfr_tests.py
  kind: new
- path: data/l2b/cards/cross-01/reference.tar
  kind: new
- path: data/l2b/cards/cross-01/card.yaml
  kind: new
- path: data/l2b/cards/cross-01/reference_spec.md
  kind: new
- path: data/l2b/cards/cross-02/spec.md
  kind: new
- path: data/l2b/cards/cross-02/hidden_tests.py
  kind: new
- path: data/l2b/cards/cross-02/nfr_tests.py
  kind: new
- path: data/l2b/cards/cross-02/reference.tar
  kind: new
- path: data/l2b/cards/cross-02/card.yaml
  kind: new
- path: data/l2b/cards/cross-02/reference_spec.md
  kind: new
- path: data/l2b/cards/cross-03/spec.md
  kind: new
- path: data/l2b/cards/cross-03/hidden_tests.py
  kind: new
- path: data/l2b/cards/cross-03/nfr_tests.py
  kind: new
- path: data/l2b/cards/cross-03/reference.tar
  kind: new
- path: data/l2b/cards/cross-03/card.yaml
  kind: new
- path: data/l2b/cards/cross-03/reference_spec.md
  kind: new
- path: data/l2b/cards/cross-04/spec.md
  kind: new
- path: data/l2b/cards/cross-04/hidden_tests.py
  kind: new
- path: data/l2b/cards/cross-04/nfr_tests.py
  kind: new
- path: data/l2b/cards/cross-04/reference.tar
  kind: new
- path: data/l2b/cards/cross-04/card.yaml
  kind: new
- path: data/l2b/cards/cross-04/reference_spec.md
  kind: new
- path: data/l2b/cards/cross-05/spec.md
  kind: new
- path: data/l2b/cards/cross-05/hidden_tests.py
  kind: new
- path: data/l2b/cards/cross-05/nfr_tests.py
  kind: new
- path: data/l2b/cards/cross-05/reference.tar
  kind: new
- path: data/l2b/cards/cross-05/card.yaml
  kind: new
- path: data/l2b/cards/cross-05/reference_spec.md
  kind: new
```

## 1. 验证器

- [x] 1.1 新建 `evaluation/l2b_validate.py`：解包 reference.tar → 跑 hidden_tests / nfr_tests → 覆盖对账 → 盲解模式（裸 agent 从 spec.md 实现）→ 输出每卡结果
- [x] 1.2 `tests/test_l2b_validate.py` 用 1 张 fixture 卡（测试内以 tmp_path 编程构造迷你卡，不新增交付清单文件）验证通过 / 失败 / 缺覆盖三种结局

## 2. web 族

- [x] 2.1 起草 web-01..05（三档分布：≤3 两张 / 4–8 两张 / >8 一张），每卡六件
- [x] 2.2 对本族运行 validate 并修正至全绿

## 3. api 族

- [x] 3.1 起草 api-01..05 同上
- [x] 3.2 validate 全绿

## 4. cli 族

- [x] 4.1 起草 cli-01..05 同上
- [x] 4.2 validate 全绿

## 5. lib 族

- [x] 5.1 起草 lib-01..05 同上
- [x] 5.2 validate 全绿

## 6. migration 族

- [x] 6.1 起草 migration-01..05 同上
- [x] 6.2 validate 全绿

## 7. cross 族

- [x] 7.1 起草 cross-01..05 同上
- [x] 7.2 validate 全绿

## 8. 清单与报告

- [x] 8.1 写 `data/l2b/l2b_manifest.json`（30 卡，族 / 档位 / REQ 数 / 测试数）；每卡目录 `data/l2b/cards/<id>/` 六件：spec.md / hidden_tests.py / nfr_tests.py / reference.tar / card.yaml / reference_spec.md
- [ ] 8.2 写 `evaluation/reports/l2b_authoring/l2b_authoring_report.md`（分布表 + 盲解结果 + 已知局限）
- [ ] 8.3 经 `/fenix-docs` 修订 `docs/help/guides/ablation-protocol.md`：在 §4 判定增补 L2 路 B 卡验收口径；新增「人工步骤：卡质量复核」一节（approve 门人工复核 30 卡，proposal「见协议『人工步骤』」即指向本节，为本次新增而非既有章节）
