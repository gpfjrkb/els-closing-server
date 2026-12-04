# 贡献

## 开始之前

1. 读 `AGENTS.md`、`docs/architecture.md`、`docs/roadmap.md`。
2. 安装 uv 与 PowerShell 7。
3. 运行：

```powershell
uv sync --dev
uv run pre-commit install
pwsh -NoProfile -File scripts/dev/check.ps1
```

## 提交

- 中文 Conventional Commits；一个提交一个意图。
- 行为改动附测试或 golden 结果。
- 架构决策先写 ADR（`/adr`）。

## PR

- 描述影响面：协议 / 会话 / 世界 / 持久化 / 控制台。
- 写清验证方式与回滚方式。
- 不提交 `data/`、`analysis/`、`state/`、`logs/`、凭据或玩家数据。
