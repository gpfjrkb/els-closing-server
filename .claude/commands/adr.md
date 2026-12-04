---
description: 新建一条 ADR（架构决策记录），自动编号并写入 docs/adr/。
argument-hint: <decision-title>
allowed-tools: Read, Write, Glob
---

1. 找到 `docs/adr/` 下最大的编号，加一。
2. 创建 `docs/adr/<编号>-<kebab-slug>.md`，包含：
   - 状态：提议 / 已接受 / 已废弃
   - 日期
   - 背景
   - 决策
   - 后果
3. 不要重复已有 ADR 的结论；引用相关 ADR。
4. 标题与正文使用简体中文。
