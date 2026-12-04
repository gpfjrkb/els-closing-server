# els-closing-server 项目规则

本文件是唯一入口规则。

## 定位

老式 MMO 客户端的独立服务端运行时，从 v315 基线接管。客户端不可改，协议固定。

三条原则：

1. 保行为，换结构。
2. 不做全量重写。
3. 先测后改。

## 目录

- `els_server/`：服务端运行时
- `gm_console/`：GM 控制台
- `config/`：示例配置
- `tests/`：测试
- `data/`、`analysis/`、`assets/`、`state/`、`logs/`：运行资产，不入库

## 命令

```powershell
uv sync --dev
uv run ruff check .
uv run ruff format --check .
uv run pytest
```

Python 一律 `uv run`，不要 `pip` / 系统 Python。

## 规则

- 不改线协议、帧头、加密、序列号语义。
- 行为改动先有 golden 或测试。
- 公开仓库：不提交凭据、私钥、证书、玩家数据、session、`.env`。
- `data/`、`analysis/`、`assets/` 走资产清单，不进 git。
- 提交用中文 Conventional Commits：`<type>(<scope>): <描述>`。
- `.ps1` UTF-8 BOM + CRLF；`.cmd` UTF-8 无 BOM + CRLF；其余 LF。
- 一处事实只写一处。

## Agent

本文件是唯一入口。只读探索用子代理，主线保留结论；不要整目录倒进上下文。
