# els-closing-server

A high-performance game world server runtime for a legacy MMO client.

面向老式 MMO 客户端的独立服务端运行时。作者已停止更新，本仓库从 v315 发布包接管，
目标是把「能跑的逆向实现」演进成**可测试、可维护、可度量**的现代服务端。

> **当前阶段：骨架。** 工程结构、工具链、CI、Agent 协作配置已就位；
> 服务端源码与运行资产按 `docs/roadmap.md` 的里程碑导入。
> 本仓库不包含游戏客户端、客户端资源、玩家数据或任何凭据。

## 状态

- [x] 仓库骨架与目录约定
- [x] Python 工程（uv / ruff / pytest）
- [x] GitHub Actions CI 与 pre-commit
- [x] Agent 开发配置（AGENTS.md / `.claude/`）
- [ ] 导入 v315 服务端基线
- [ ] 录制 golden trace
- [ ] 写路径与并发模型重构

## 目标架构

```
客户端
  → 网关：TLS / 帧 / 认证 / 限流 / 背压 / 原生编解码
     → 会话 actor：每账号串行 mailbox
        → 世界分片：城镇 / 队伍 / 副本房间（各自状态与锁）
           → 命令处理器：同步、显式返回 Reply
              → 持久化端口 → 写后置队列 → SQLite / Postgres
        ← Reply / mailbox / 事件总线
  ← 出口调度：合并、预算、优先级
```

详细说明见 [`docs/architecture.md`](docs/architecture.md)，
实施顺序见 [`docs/roadmap.md`](docs/roadmap.md)。

## 目录

| 路径 | 用途 |
|---|---|
| `els_server/` | 服务端运行时（待导入 v315 基线） |
| `gm_console/` | GM 控制台（待导入） |
| `tests/` | 单元、集成、golden、协议测试 |
| `tools/elsbench/` | 压测与回放工具 |
| `docs/` | 架构、路线、ADR、约定 |
| `scripts/` | 开发与运维脚本 |
| `deploy/` | systemd / 部署模板 |
| `config/` | 示例配置；真实配置不入库 |
| `data/`、`analysis/` | 运行资产，不入库，按清单拉取 |

## 快速开始

```powershell
uv sync --dev
uv run pytest
pwsh -File scripts/dev/check.ps1
```

## 约定

- 提交信息：中文 Conventional Commits。
- Python 命令一律 `uv run`。
- 详细规则见 [`AGENTS.md`](AGENTS.md) 与 [`docs/conventions.md`](docs/conventions.md)。

## 许可与第三方权利

本仓库是独立延续项目，不包含游戏客户端或客户端资源。
导入的上游服务端代码、逆向产物的权利归属与再分发条件由仓库所有者负责确认，
详见 [`NOTICE.md`](NOTICE.md)。
