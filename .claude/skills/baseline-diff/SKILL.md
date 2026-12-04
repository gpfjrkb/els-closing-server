---
name: baseline-diff
description: 将当前代码与 v315-baseline 标签或发布包归档做差异比对，区分「行为变化」与「纯结构调整」。
---

# baseline-diff

## 目的

接管后所有改动都要能回答两个问题：

1. 相对 v315 基线，行为变了吗？
2. 变的是协议、状态迁移，还是仅内部结构？

## 步骤

1. 确认基线：`git tag -l 'v315*'`；没有则用归档 zip 的 sha256 核对。
2. 代码差异：

```powershell
git diff v315-baseline..HEAD --stat
git diff v315-baseline..HEAD -- els_server/protocol els_server/storage
```

3. 行为差异：跑 `tests/golden/`，对比 baseline 版本的出站帧。
4. 数据差异：对比关键表的行数与关键字段（排除时间列）。
5. 输出结论：纯结构 / 协议变化 / 状态变化 / 未验证。

## 规则

- 不以「文件没改」推断行为没变；运行期注入、配置、数据都可能影响。
- 不把大段 diff 贴进对话；给出文件、函数与一句话结论。
