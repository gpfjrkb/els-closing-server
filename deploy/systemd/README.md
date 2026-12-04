# systemd

服务单元模板占位。

约定：

- 使用 `EnvironmentFile` 注入运行时 token，不把凭据写进 unit。
- `WorkingDirectory` 指向部署根，`ExecStart` 使用项目 venv 的 Python。
- 优雅停止：写 stop 文件或发送 SIGTERM，等待 checkpoint 后退出。
- 不在 unit 里写死用户主目录；用 `%h` 或部署时替换。
