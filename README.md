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
├─ friends_wire.py  JSON 握手信封
├─ gateway.py       JSON 握手、认证、welcome 密钥轮换、帧循环
├─ session.py       每账号串行 mailbox
├─ world.py         分片锁与周期调度
├─ domain.py        命令 / 回复 / 处理器注册
├─ db/              SQLAlchemy 基础设施
│  ├─ engine.py     Database / 会话工厂
│  ├─ write_behind.py
│  ├─ kv.py
│  └─ metadata.py   汇总所有模型
├─ accounts/        账号领域
│  ├─ models.py     accounts / passwords / sessions
│  └─ registry.py   认证、注册、登录、限流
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
# 首次创建账号，输出只显示一次的 token
uv run python -m els_server --config config/server.toml --create-account tester
# 启动游戏服
uv run python -m els_server --config config/server.toml
```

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
- 默认带 `aiosqlite`，SQLite 开箱可用；PostgreSQL / MySQL 装对应 extra：
  `uv sync --extra postgres` 或 `uv sync --extra mysql`。
- 默认 `sqlite+aiosqlite` 只是本地默认；生产把 `database_url` 换成对应后端。
- `auto_create_schema = true` 只用于本地；生产用 Alembic 迁移。
- 写路径经 `WriteBehind` 批提交，业务代码不直接开事务。

## 当前边界

- 协议帧、事件、welcome、JSON 握手已实现。
- 账号库支持 token 认证、注册、密码登录、resume 与 session。
- `relay` / `client-notices` / `diagnostic` 分支未移植。
- 游戏业务处理器尚未移植；持久化目前是账号表 + KV 骨架。
- 客户端不可改，线格式保持不变。
