# els-closing-server 项目规则

本文件是所有 AI Agent 与人类协作者的**唯一入口规则**。

## 定位

本仓库是一款老式 MMO 客户端的**独立服务端运行时**。原作者已停止更新，本项目从 v315
发布包接管，目标是把「能跑的逆向实现」演进成**可测试、可维护、可度量**的现代服务端。

当前阶段：**骨架**。源码与运行资产按 `docs/roadmap.md` 的里程碑导入。

三条总原则：

1. **协议固定**：客户端不可改，服务端必须保持线格式兼容。
2. **保行为、换结构**：领域行为是多年逆向的资产，先保行为，再改结构。
3. **不做全量重写**：内核可以重写，领域层按模块渐进迁移。

## 目录

| 路径 | 用途 | 是否入库 |
|---|---|---|
| `els_server/` | 服务端运行时（待导入 v315 基线） | 是 |
| `gm_console/` | GM 控制台（待导入） | 是 |
| `tests/` | 单元、集成、golden、协议测试 | 是 |
| `tools/elsbench/` | 压测与回放工具 | 是 |
| `docs/` | 架构、路线、ADR、约定 | 是 |
| `scripts/` | 开发与运维脚本 | 是 |
| `deploy/` | systemd / 部署模板 | 是 |
| `config/` | 示例配置；真实配置不入库 | 示例入库 |
| `data/` | 游戏静态数据 | **否**（资产清单） |
| `analysis/` | 运行期分析数据 / 逆向产物 | **否**（资产清单） |
| `assets/` | 本地资产缓存 | **否** |
| `state/`、`logs/` | 运行期状态与日志 | **否** |

## 技术栈与命令

- Python：3.14（生产基线 3.14.7；free-threaded 与否待基准后决定）
- 包管理：`uv`。不要用 `pip` / `python` 直接跑项目命令。
- 脚本：PowerShell 7（`pwsh`）；JS/TS 一律 Bun。
- 常用命令：

```powershell
uv sync --dev                        # 同步依赖
uv run pytest                        # 测试
uv run ruff check .                  # lint
uv run ruff format --check .         # 格式检查
pwsh -File scripts/dev/check.ps1     # 全量检查
```

## 硬规则

1. **协议固定**：不改线格式、帧头、加密、序列号语义。客户端不可改。
2. **先测后改**：任何影响行为的改动，必须先有 golden trace 或单元测试；没有覆盖就先补测试。
3. **保行为、换结构**：领域逻辑可以搬家、拆接口，但对外回复字节与状态迁移必须一致。
4. **不做全量重写**：内核可以重写，领域层按模块渐进迁移。
5. **公开仓库**：禁止提交账号、token、私钥、证书、玩家数据、session 文件、`.env`。
6. **大文件**：`data/`、`analysis/`、`assets/` 不进 git；用 `assets/manifest.json` + 拉取脚本。
7. **提交信息**：中文 Conventional Commits，格式 `<type>(<scope>): <简短描述>`；
   type 用 `feat/fix/refactor/style/chore/docs/test/ci/perf`，scope 指向模块或工具链。
8. **换行与编码**：`.ps1` 用 UTF-8 with BOM + CRLF；`.cmd` 用 UTF-8 无 BOM + CRLF；
   其余文本 LF；`.sh` 必须 LF。
9. **一处事实只写一处**：现状进 `docs/`，历史与决策进 ADR，不重复维护。
10. **不伪造结论**：没测过的写「未验证」，失败的测试如实报告。

## 工作流

1. 读 `docs/architecture.md` 与 `docs/roadmap.md`，确认当前阶段。
2. 写变更前先定位影响面：协议 / 会话 / 世界 / 持久化 / 控制台。
3. 能复现的先复现；不能复现的先补取证。
4. 小步提交，一个提交一个意图；重构与行为修改分开。
5. 改完跑 `scripts/dev/check.ps1`；行为改动再跑 golden。
6. 架构决策写 ADR；运维变更写 `deploy/` 或对应服务文档。

## Agent 协作

- 本文件是所有 AI Agent（Claude Code、Codex 等）的唯一入口规则。
- 子代理：`.claude/agents/protocol-analyst.md`、`.claude/agents/migration-reviewer.md`。
- 技能：`.claude/skills/golden-trace/`、`.claude/skills/baseline-diff/`。
- 命令：`/verify`、`/adr`。
- 探索用子代理，结论回主线；不要把大段文件内容倒进上下文。

## 禁止

- 提交 `data/`、`analysis/`、`state/`、`logs/`、`assets/`。
- 提交任何凭据、证书私钥、玩家数据、session。
- 直接改客户端或线协议。
- 在未测的情况下改领域行为。
- 把 `pip install` / 系统 Python 写进脚本或文档。
- 在根目录堆散落文件；一次性脚本放 `scratch/`（不入库）。
