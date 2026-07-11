# Claude Code 转 Codex：项目与对话接手

把本机 Claude Code 的项目、Session 对话记录、关键上下文和可选 Skills 整理给 Codex，并在 Codex 左侧栏按项目创建可继续工作的独立任务。

它不是云同步，也不会伪造 Codex 原生聊天历史。它做的是更可靠的 Handoff：保留来源 Session ID 和可读的对话文本，让 Codex 知道每个项目做到了哪里、改过哪些文件、有哪些决定和下一步。

## 最简单的用法

把这个仓库地址发给 Codex：

```text
请安装并使用这个 Skill：
https://github.com/CalebYcj/claude-codex-handoff

先检查我本机 Claude Code 的项目和 Session。让我选择全部或指定项目/对话，然后把它们分别接手到 Codex。不要合并不同 Session，不要修改 Codex 登录状态和数据库。
```

Codex 会依次帮你：

1. 找到本机 `~/.claude/projects` 中的 Claude Code Session。
2. 按 JSONL 里的真实项目路径 `cwd` 整理项目，而不是只看文件夹名称。
3. 让你选择全部内容、指定项目或指定 Session。
4. 导出每条对话、项目 Key Context、可选项目文件和 Skills。
5. 过滤常见的 `.env`、登录信息、私钥、浏览器数据、`.git`、`node_modules` 等内容。
6. 在 Codex 中正式打开项目。
7. 每条 Claude Session 对应创建一条独立 Codex 任务。
8. 检查项目数量、任务数量、项目路径和敏感文件排除结果。

## 适用场景

- 同一台电脑从 Claude Code 切换到 Codex。
- 把 Claude Code 项目和历史上下文带到另一台装有 Codex 的电脑。
- 只迁移某些 Project 或 Session。
- 把 Claude Skills 一并交给 Codex 检查和适配。
- 保留 Claude 的历史工作证据，同时让 Codex 从当前项目状态继续。

## 已验证

我们在真实 Windows 环境中用两个 Claude Code 项目、四条独立 Session 做过验收：

- Codex 左侧栏出现两个项目。
- 每个项目下出现两条独立任务。
- 四条任务分别读取自己的 Claude JSONL 和项目文件；跨机器导出则使用生成的 transcript。
- 一条“存储目录与实际项目路径容易混淆”的 Session，被正确按照 JSONL `cwd` 分组。
- Codex 原有登录状态、项目和任务未被替换。

Python 脚本只使用标准库，可在 Windows 和 macOS 运行；当前公开验收基线是 Windows。macOS 项目注册流程使用 `codex app <project-path>`。

## 能迁移什么

| 内容 | 结果 |
|---|---|
| Claude Code 本地 JSONL Session | 每条生成独立 transcript 和 Codex 接手任务 |
| Project Key Context | Codex 根据对话与项目文件重新整理 |
| 项目文件 | 跨机器时可选复制，并执行过滤 |
| `~/.claude/skills` | 用户明确选择后可导出，目标端需检查兼容性 |
| 多项目、多 Session | 按 JSONL `cwd` 分组，一条 Session 对应一条任务 |

## 做不到什么

- 不能把 Claude 的聊天气泡 1:1 变成 Codex 原生聊天气泡。
- 导出的 transcript 保留用户/Claude 文本，以及可识别的工具名和文件路径；完整工具结果可能包含密钥，因此默认不写入迁移包。
- 不能继续运行当时的 Claude 模型、思考状态或工具进程。
- 不能直接读取 Claude 网页端或云端独有的历史；必须先让数据落到本地或完成官方导出。
- 不能保证 Windows 与 macOS 的绝对路径、依赖和环境完全相同。
- 不复制 Claude/Codex 登录状态、认证文件、环境变量和私钥。
- Claude Skill 与 Codex Skill 即使都使用 `SKILL.md`，仍可能需要目标端 Agent 做兼容性检查。

## 命令行工具

普通用户不需要手动运行，交给 Codex 即可。

```bash
python scripts/inspect_claude_sessions.py --json
python scripts/export_claude_handoff.py --output ./claude-handoff --copy-project-files --copy-skills --json
python scripts/verify_claude_handoff.py ./claude-handoff --json
```

选择指定内容：

```bash
python scripts/export_claude_handoff.py --output ./claude-handoff --project-cwd "/path/to/project" --session-id "session-id" --json
```

`--project-cwd` 和 `--session-id` 都可以重复使用；同时提供时取交集。

如果同一条 JSONL 中真的出现多个 `cwd`，导出会停止。确认正确路径后使用：

```bash
python scripts/export_claude_handoff.py --output ./claude-handoff --session-id "session-id" --cwd-override "session-id=/correct/project/path" --json
```

如果 JSONL 存在损坏行，默认停止。只有确认可以接受不完整 transcript 时才使用 `--allow-malformed`。

## 安全设计

默认不直接修改 Codex 的 SQLite、`session_index.jsonl` 或整个 `~/.codex`。项目必须通过 Codex Desktop 的正式打开入口注册，任务通过 Codex 的任务创建入口生成。

项目文件复制时会排除常见敏感路径和私钥内容标记：

- `auth.json`
- `.env`、`.env.*`
- 私钥和证书密钥
- OpenSSH/PEM/PKCS/PuTTY 私钥及 `.git-credentials` 等常见凭据
- Cookies、Login Data、Local Storage、Session Storage
- `.git`、`node_modules`、`.venv`、`venv`
- socket、IPC、Singleton 运行文件

自定义文件名或自定义格式中的密钥无法仅靠过滤器得到绝对保证。把迁移包发送给别人或上传公共平台之前，仍应检查其中内容。

## 安装

可让 Codex 直接从 GitHub 安装，也可以把仓库目录放进：

- Windows：`%USERPROFILE%\.codex\skills\claude-codex-handoff`
- macOS：`~/.codex/skills/claude-codex-handoff`

重新打开 Codex 后，可以说：

```text
使用 $claude-codex-handoff，把我的 Claude Code 项目和对话接手到 Codex。
```

## License

MIT

---

# Claude Code to Codex Handoff

Move local Claude Code projects, JSONL sessions, key context, and optional skills into Codex as separate, project-scoped handoff tasks.

This is not cloud sync or a 1:1 reconstruction of native chat bubbles. It preserves the source transcript and creates a practical continuation point in Codex.

## Quick start

Give this repository to Codex:

```text
Install and use this Skill:
https://github.com/CalebYcj/claude-codex-handoff

Inspect my local Claude Code projects and sessions, let me select all or specific items, then create one Codex handoff task per Claude session under the correct project. Do not merge sessions or replace Codex state.
```

The workflow inventories `~/.claude/projects`, groups sessions by the JSONL `cwd`, exports selected transcripts and filtered project files, registers projects through Codex Desktop, creates separate Codex tasks, and verifies counts and paths.

## Boundaries

- Local Claude Code sessions only; cloud-only or web sessions must first be exported or materialized locally.
- Historical handoff, not native synchronization.
- Exported transcripts keep user/assistant text and safe tool/path summaries, but omit full tool-result bodies that may contain secrets.
- Common authentication files, environment files, private keys, browser storage, and runtime sockets are filtered. Custom secret formats still require package review before sharing.
- OS-specific paths and dependencies may need repair after a cross-machine move.
- Claude skills may require compatibility review before Codex uses them.

## Validation

The current baseline was validated on Windows with two real Claude Code projects and four independent sessions. The scripts use only the Python standard library and are designed to run on Windows and macOS.

## License

MIT
