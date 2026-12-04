# els_server

v315 服务端运行时将在此目录导入。当前为占位。

导入原则：

- 保留作者原始目录布局（`domain/`、`protocol/`、`storage/`、`data/`），
  避免路径常量与相对引用失效。
- 导入后打 tag `v315-baseline`，作为后续所有行为对比的基线。
- 先跑通 `--check` 与 staging 登录，再开始结构改动。
- 领域层保行为；内核层按 `docs/roadmap.md` 渐进重构。

`data/` 与 `analysis/` 不进入本目录的 git 跟踪；运行资产由 `assets/` 清单拉取。
