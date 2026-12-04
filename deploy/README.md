# deploy

部署模板与运维说明。

- `systemd/`：服务单元模板；真实 unit 文件由部署环境生成，不在此提交凭据。
- 服务端配置从 `config/server.example.toml` 派生，真实 `server.toml` 不入库。
- 证书、token、数据库、日志均在部署目录，不进 git。
