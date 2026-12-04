# els-closing-server 项目规则

本文件是唯一入口规则。

## 定位

老式 MMO 客户端的独立服务端运行时，从 v315 基线**重构**而来。

- v315 原树是仓库外的只读参考，不复制进本仓库。
- 行为按模块移植到 `src/els_server/`，不是把作者目录整体搬入。
- 客户端不可改，线协议固定。

三条原则：

1. 保行为，换结构。
2. 不做全量重写；按模块迁移。
3. 先测后改。

## 结构

- `src/els_server/protocol.py`：帧、事件、welcome 编解码
- `src/els_server/friends_wire.py`：JSON 握手信封
- `src/els_server/gateway.py`：JSON 握手、认证、welcome 密钥轮换、帧循环
- `src/els_server/session.py`：每账号串行 mailbox
- `src/els_server/world.py`：分片锁、周期调度
- `src/els_server/domain.py`：命令、回复、处理器注册
- `src/els_server/db/`：SQLAlchemy 引擎、写后置、KV、模型汇总
- `src/els_server/accounts/`：账号模型与注册表
- `src/els_server/app.py`：组合根与生命周期
- `src/els_server/config.py`：TOML 配置
- `src/els_server/observability.py`：日志与指标
- `src/els_server/control/`：FastAPI 控制面（独立进程，不承载游戏协议）

## 命令

```powershell
uv sync --dev
uv run ruff check .
uv run ruff format --check .
uv run pytest
uv run alembic upgrade head
uv run python -m els_server --config config/server.toml
uv run python -m els_server --config config/server.toml --create-account tester
uv run els-control --config config/server.toml --host 127.0.0.1 --port 18765
```

Python 一律 `uv run`，不要 `pip` / 系统 Python。

## 控制面规则

- 控制面只做 HTTP/JSON：GM 控制台、玩家自助、健康检查、指标。
- 游戏协议只能走 asyncio 网关，不要试图塞进 FastAPI/uvicorn。
- 控制面与游戏服独立进程、独立重启；共享数据库，不共享内存状态。
- `/api/v1/admin/*` 必须校验 API Key；密钥从环境变量或本地配置读，不入库。

## 数据库规则

- 只用 SQLAlchemy 2.0 async；不要在业务代码里直接 `sqlite3` 或手写连接。
- 模型按领域放 `<feature>/models.py`，在 `db/metadata.py` 汇总；每个新表配一条 Alembic revision。
- `db/engine.py` 只负责引擎/会话；仓储放对应领域或 `db/`，不要把表定义塞进 `engine.py`。
- 业务写入走 `WriteBehind`；不要在请求路径里直接提交长事务。
- 本地可开 `auto_create_schema`；生产只走 `alembic upgrade head`。
- `aiosqlite` 默认随运行时安装，用于 SQLite；PostgreSQL/MySQL 用对应 extra。
- `database_url` 不得把密码提交进仓库；部署用环境变量或本地配置。

## 规则

- 不改线协议、帧头、加密、序列号语义。
- 移植一个领域模块前，先给它写测试或 golden 场景。
- 公开仓库：不提交凭据、私钥、证书、玩家数据、session、`.env`。
- `data/`、`analysis/`、`assets/`、`state/`、`logs/` 不入库。
- 提交用中文 Conventional Commits：`<type>(<scope>): <描述>`。
- `.ps1` UTF-8 BOM + CRLF；`.cmd` UTF-8 无 BOM + CRLF；其余 LF。
- 一处事实只写一处。

## Agent

本文件是唯一入口。只读探索用子代理，主线保留结论；不要整目录倒进上下文。
