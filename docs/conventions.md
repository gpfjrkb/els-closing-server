# 约定

## 命名

| 对象 | 规则 | 例 |
|---|---|---|
| 分支 | `<type>/<kebab-slug>` | `refactor/session-actor` |
| 提交 | `<type>(<scope>): <简短描述>` | `fix(storage): 限制发放事务时长` |
| 文档 | 中文文件名或英文小写 | `architecture.md`、`ADR` |
| 脚本 | `Verb-Noun.ps1` / `verb-noun.sh` | `Start-Staging.ps1` |
| 探针 | 前缀 `_` | `_diag_frames.py` |

## 提交

- 使用中文 Conventional Commits；scope 指向模块、能力或工具链。
- 标题必须说明真实变更，禁止「清理」「优化」「调整」「更新」这类模糊词。
- 一个提交一个意图；重构与行为修改分开。
- 多处变更在标题下空一行，用 `- ` 列表逐条说明。
- 示例：

```text
fix(storage): 限制 GM 批量发放的单事务时长

- 将称号/定制/衣柜发放改为每 512 行一个短事务
- 读取与编码预检移出写事务
- 新增发放回执的幂等校验
```

## 分支与 PR

- `main` 保持可运行。
- 功能与重构走短分支，PR 描述写清影响面、测试与回滚。
- 行为改动必须在 PR 里附 golden 或测试结果。

## 测试

- `tests/unit/`：纯逻辑，秒级。
- `tests/integration/`：数据库、存储、会话生命周期。
- `tests/protocol/`：编解码、畸形输入、fuzz。
- `tests/golden/`：录制回放，按场景命名。
- 没有测试的行为改动不合入。

## 编码

- Python：UTF-8、LF、4 空格、行宽 120。
- PowerShell：UTF-8 with BOM、CRLF。
- `.cmd`：UTF-8 无 BOM、CRLF，首行 `chcp 65001 >nul`。
- Shell：LF。
- 二进制与大文件不入库。

## 数据与资产

- `data/`、`analysis/`、`assets/` 不进入 git。
- `assets/manifest.json` 记录路径、大小、sha256 与来源。
- 拉取脚本必须校验 sha256；失败即中止。
- 运行期状态 `state/`、日志 `logs/` 永不入库。

## 文档

- 现状写 `docs/`；决策写 `docs/adr/`；一次性过程写外部笔记或 PR 描述。
- 同一事实只写一处，其他位置链接过去。
