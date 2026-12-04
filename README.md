# els-closing-server

老式 MMO 客户端的独立服务端运行时。作者停更后从 v315 基线接管。

**状态：骨架。** 目前只有工程边界、配置模板与 CI；v315 源码与资产在下一步导入。

## 目标

- 保持线协议与客户端兼容。
- 领域逻辑保行为；内核逐步换成更清晰的并发、写路径与调度。
- 先有 golden trace 和压测，再改结构。

## 目录

```
els_server/     服务端运行时（待导入）
gm_console/     GM 控制台（待导入）
config/         示例配置
tests/          测试
```

`data/`、`analysis/`、`assets/`、`state/`、`logs/` 不入库，按资产清单拉取。

## 命令

```powershell
uv sync --dev
uv run ruff check .
uv run ruff format --check .
uv run pytest
```

## 规则

见 [AGENTS.md](AGENTS.md)。

## 说明

本仓库不包含客户端、客户端资源、玩家数据或凭据。
上游代码的权利与再分发条件由仓库所有者确认。
