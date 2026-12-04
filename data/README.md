# data

游戏静态数据目录，**不进入 git**。

- 来源：v315 发布包的 `els_server/data/`。
- 校验：`assets/manifest.json` 记录每个文件的 size 与 sha256。
- 拉取：`pwsh -File scripts/dev/Fetch-Assets.ps1`（或按部署环境的资产流程）。
- 不要手工修改运行数据；需要改内容时走生成脚本并更新清单。
