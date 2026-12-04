# els-closing-server

老式 MMO 客户端的独立服务端运行时。作者停更后从 v315 基线接管，按我们自己的骨架重构。

v315 原树只作为**仓库外的只读参考**，不复制进本仓库；行为按模块移植进 `src/els_server/`。

## 结构

```
src/els_server/
├─ __main__.py      游戏服入口：加载配置、信号、优雅关停
├─ app.py           游戏服组合根与生命周期
├─ config.py        TOML 配置与校验
├─ protocol.py      线协议编解码（帧 / 事件 / welcome）
├─ gateway.py       TLS、帧读取、连接 → 会话
├─ session.py       每账号串行 mailbox
├─ world.py         分片锁与周期调度
├─ domain.py        命令 / 回复 / 处理器注册
├─ models.py        SQLAlchemy 模型
├─ storage.py       SQLAlchemy 异步仓储与写后置队列
├─ observability.py 结构化日志与计数器
└─ control/         FastAPI 控制面（独立进程）
   ├─ app.py        应用工厂与 CLI
   ├─ deps.py       DB 依赖、API Key 校验
   └─ routes/       health、status、后续 GM/玩家 API
```

## 运行

```powershell
uv sync --dev
Copy-Item config/server.example.toml config/server.toml
uv run python -m els_server --config config/server.toml
```

本地联调时把 `dev_mode` 设为 `true`；生产环境必须换成真正的认证实现。

控制面是独立进程：

```powershell
uv run els-control --config config/server.toml --host 127.0.0.1 --port 18765
```

## 控制面

- FastAPI + uvicorn，只处理 HTTP/JSON，不承载游戏协议。
- 与游戏服独立部署、独立重启；共享同一个 `database_url`。
- `/healthz`、`/readyz` 公开；`/api/v1/*` 后续接 GM 与玩家自助。
- 设置 `ELS_CONTROL_API_KEY` 后，`/api/v1/admin/*` 需要 `X-API-Key`。

## 检查

```powershell
uv run ruff check .
uv run ruff format --check .
uv run pytest
uv run alembic upgrade head        # 生产/部署用迁移；本地也可用 auto_create_schema
```

## 数据库

- ORM：SQLAlchemy 2.0 async，同一套模型适配 SQLite / PostgreSQL / MySQL。
- SQLite 驱动 `aiosqlite` 是可选依赖：本地/测试用 `uv sync --dev` 或 `--extra sqlite`；
  生产用 `uv sync --no-dev --extra postgres`（或 `--extra mysql`），运行时不再携带 SQLite 驱动。
- 默认 `sqlite+aiosqlite` 只是本地默认；生产把 `database_url` 换成对应后端。
- `auto_create_schema = true` 只用于本地；生产用 Alembic 迁移。
- 写路径经 `WriteBehind` 批提交，业务代码不直接开事务。

## 当前边界

- 协议帧、事件、welcome 已实现；游戏业务处理器尚未移植。
- 认证握手是占位实现；`dev_mode` 仅用于本地。
- 持久化只有最小 KV 仓储；领域表结构随后续模块加入。
- 客户端不可改，线格式保持不变。
