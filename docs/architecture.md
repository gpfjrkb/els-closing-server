# 架构

> 本文只记录**结构性事实与目标边界**，不重复运行手册。历史排障与逆向过程放 ADR 或外部笔记。

## 1. 现状（v315 基线）

| 项 | 数值 |
|---|---:|
| `els_server` Python 文件 | 1320 个 |
| 总行数 / 体积 | 169,836 行 / 10.1 MB |
| `domain/` / `storage/` / `protocol/` | 702 / 362 / 204 个文件 |
| 最大业务文件 | `application.py` 2090 行、`local_session.py` 2671 行、`dungeon_workers.py` 1601 行 |
| 静态数据 | `els_server/data` 约 212.8 MB；`analysis/` 约 350.7 MB |
| 冷启动 | 约 50 秒，`gc.freeze` 冻结约 110 万对象 |
| 线上存档 | `integrated.sqlite3` 约 149 MB |

运行形态：单进程、单 asyncio loop；TLS 1.2+；自定义二进制帧
（8 字节头 + DES-CBC + 截断 HMAC-MD5）；事件体为大端 struct。

```
客户端
  │ TLS
  ▼
GameServer（asyncio）
  ├─ TLS / 帧读取 / 认证
  └─ 每连接一个 task → application.call(handler)
        │  asyncio 层：周期调度、实时状态、出口预算
        ▼
  BoundedBusinessQueue → 单线程 executor（普通业务）
        ├─ 全局 world_lock（跨房间共享状态）
        ├─ DungeonWorkers 专用 lane（dungeon/death/door/pickup/town/upkeep）
        └─ EconomyWorkers
        ▼
  SQLite（WAL、自定义 busy_timeout、写锁计时、批量提交）
```

### 已知结构问题

1. 普通业务只有一个 worker 线程；副本等另有 lane，但所有 lane 最终共享同一个 SQLite 写者。
2. `world_lock` 让不相关的房间互相等待。
3. 单个慢事务会放大成整连接 fail-closed（2026-11-21 曾因 GM 发放持锁 15 秒导致玩家死亡落库超时掉线）。
4. 编解码全在 Python；高频包放大 CPU。
5. 冷启动与静态数据解析耗时高。
6. 有指标但没有负载测试与端到端 SLO。

## 2. 边界

重构按四层划分，**领域层保行为，内核层换结构**：

| 层 | 内容 | 策略 |
|---|---|---|
| 网关 | TLS、帧、认证、限流、背压 | 可重写；先保留 asyncio，必要时原生加速 |
| 会话 | 连接生命周期、每账号 mailbox | 从「每连接 task」收敛为 actor 模型 |
| 世界 | 城镇、队伍、副本房间、周期调度 | 按房间分片，缩小全局锁 |
| 领域 | 命令处理器、规则、状态迁移 | 尽量原语义迁移，按模块补测试 |
| 持久化 | SQLite、写事务、回执 | 引入写后置队列与仓储接口 |
| 观测 | 日志、指标、追踪 | 从 JSONL 指标升级为 SLO 闭环 |

## 3. 目标形态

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

### 设计约束

- 客户端协议不可变；所有优化必须在服务端内部完成。
- 领域处理器保持同步执行语义，便于复用既有逆向逻辑。
- 跨分片只通过显式消息，不共享可变对象。
- 写事务有硬上界；长操作必须拆批或转异步。
- 所有外部副作用可重放、可幂等。

## 4. 相关文档

- 路线与里程碑：[`roadmap.md`](roadmap.md)
- 命名与提交约定：[`conventions.md`](conventions.md)
- Agent 工作流：[`agent-workflow.md`](agent-workflow.md)
- 接管决策：[`adr/0001-takeover.md`](adr/0001-takeover.md)
- 基线与资产策略：[`adr/0002-baseline-assets.md`](adr/0002-baseline-assets.md)
