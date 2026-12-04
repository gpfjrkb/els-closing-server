# Agent 工作流

## 入口

1. 读 `AGENTS.md`（共同规则）。
2. 读 `docs/architecture.md` 与 `docs/roadmap.md`（当前阶段与边界）。
3. 读相关 ADR，确认已做的决策。

## 角色

| 角色 | 文件 | 用途 |
|---|---|---|
| 协议分析 | `.claude/agents/protocol-analyst.md` | 线协议、帧、发包语义、golden 场景 |
| 迁移审查 | `.claude/agents/migration-reviewer.md` | DB 迁移、事务、回执、锁 |
| 技能 | `.claude/skills/golden-trace/` | 录制与回放流程 |
| 技能 | `.claude/skills/baseline-diff/` | 与 v315 基线对比 |
| 命令 | `/verify` | 运行全量检查 |
| 命令 | `/adr` | 新建 ADR |

## 工作循环

```
理解影响面 → 复现/取证 → 写测试 → 小步改 → 跑检查 → 更新文档/ADR → 提交
```

- 只读探索交给子代理；主线只保留结论、文件引用与待办。
- 任何行为改动先问：影响协议吗？影响持久化吗？影响并发吗？
- 无法复现的问题，先补日志与取证，不猜。
- 改动跨多个层时拆成多个提交，按依赖顺序。

## 验证

```powershell
pwsh -NoProfile -File scripts/dev/check.ps1
```

行为改动额外跑对应 golden 场景；涉及存储的改动附数据库快照对比。

## 红线

- 不伪造测试结果；失败要贴真实输出。
- 不用兜底 `try/catch` 或撤回提交掩盖真实问题。
- 不在未确认目标账号/仓库的情况下推送。
- 不把凭据、玩家数据、证书私钥写入代码、文档或提交信息。
