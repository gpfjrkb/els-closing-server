# ADR 0002：源码入库、运行资产走清单

- 状态：已接受
- 日期：2026-12-04

## 背景

v315 发布包中，代码约 10 MB，`els_server/data` 约 212.8 MB，`analysis/` 约 350.7 MB。
全部入 git 会让仓库膨胀、clone 变慢，也会让差异难以阅读。

## 决策

1. `els_server/`、`gm_console/`、`tests/`、`tools/`、`docs/`、`scripts/`、`deploy/` 入 git。
2. `data/`、`analysis/`、`assets/`、`state/`、`logs/` 不入 git。
3. 运行资产用 `assets/manifest.json` 记录路径、大小、sha256 与来源；
   用拉取脚本校验后落到本地。
4. v315 源码基线打 tag `v315-baseline`，不额外复制一份 `upstream/` 目录。

## 后果

- 仓库保持轻量，代码历史清晰。
- 新环境需要先拉取资产才能启动服务；CI 只跑不依赖资产的单元测试。
- 资产来源必须可追溯；变更资产要更新清单与校验值。
