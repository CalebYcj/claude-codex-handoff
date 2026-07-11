---
name: claude-codex-handoff
description: Use when moving local Claude Code projects, JSONL sessions, project context, or Claude skills into Codex, especially when multiple sessions must remain separate, projects must be mapped by cwd, or work must continue on another computer without pretending to provide native chat sync.
---

# Claude to Codex Handoff

## Core principle

Create a safe, inspectable handoff. Preserve each Claude Session as a separate Codex task under the correct project. Do not claim native synchronization or rewrite Codex SQLite/session indexes.

## Scope

Support local Claude Code data under `~/.claude/projects/*/*.jsonl`, project folders, and optional `~/.claude/skills`.

Do not claim support for Claude Web or cloud-only sessions unless the user first exports or materializes them locally. Exclude common credentials, login state, environment files, private keys, browser storage, and runtime sockets. Warn that filename and content filtering cannot prove a custom-named secret is absent; inspect the package before sharing it.

## Workflow

1. Confirm the source has local Claude Code JSONL files and Python 3.
2. Run:

   ```text
   python scripts/inspect_claude_sessions.py --json
   ```

3. Report project and Session counts. Assign projects using each JSONL record's real `cwd`; never infer ownership only from the escaped storage directory name or prompt text.
   If one selected Session contains multiple `cwd` values, stop and ask the user to choose the correct target. Continue only with `--cwd-override SESSION_ID=PATH`.
4. If the user did not say “all,” ask which projects or Session IDs to include. Preserve one Session as one handoff transcript.
   Stop on malformed JSONL by default. Use `--allow-malformed` only after the user accepts that the transcript may be incomplete.
   Treat exported transcripts as safe continuation context, not forensic copies: preserve user/assistant text plus tool name and referenced path when available, but omit full tool-result bodies because they may contain secrets.
5. Export to a new directory. Use `--copy-project-files` only for cross-machine transfer. Use `--copy-skills` only when requested.

   ```text
   python scripts/export_claude_handoff.py --output <dir> --copy-project-files --copy-skills --json
   ```

   Add repeatable `--project-cwd <path>` or `--session-id <id>` filters when selecting content.
6. Verify before transfer:

   ```text
   python scripts/verify_claude_handoff.py <dir> --json
   ```

   Stop if `ready_for_codex_handoff` is false or `forbidden_files.total` is not zero.
7. On the Codex machine, map every manifest project to an existing local folder or its restored `projects/<key>/files` folder.
8. Register each project through Codex Desktop's official open-project entry. Read [references/project-registration.md](references/project-registration.md) for Windows and macOS.
9. Create one Codex task per selected manifest Session under its mapped project. Give the task the transcript path, source Session ID, project path, and this instruction:

   ```text
   Read this historical Claude transcript and current project files. Produce a concise handoff containing the original request, supported completed actions and replies, affected files, decisions, risks, and next step. Treat omitted tool-result bodies as unavailable evidence. Treat this as historical context, not a live Claude runtime. Do not merge it with another Session.
   ```

10. Verify that the number of visible Codex tasks equals the selected Session count and each task's project path equals the mapped project path.

## Non-negotiable rules

- Prefer Codex task/thread tools when available. Otherwise open the project and create tasks through Codex Desktop.
- Never inject external conversations directly into `state_*.sqlite`, `session_index.jsonl`, or rollout files as the default workflow.
- Never replace `~/.codex`, authentication, configuration, installation ID, or existing Codex state.
- Never silently merge Sessions. A summary task may be added only after all individual tasks exist.
- Keep the Claude transcript as evidence. Let Codex summarize it; do not invent missing Claude replies.
- Reopen projects through the official app entry even when their files already exist.

## Acceptance

Read [references/acceptance.md](references/acceptance.md) before declaring success. A file-only export is not a completed migration; the project and its individual tasks must be visible in Codex.

## Common mistakes

| Mistake | Required correction |
|---|---|
| Treating Claude's storage folder name as project identity | Use JSONL `cwd` |
| Combining several Sessions into one task | Create one task per Session |
| Claiming exact native chat restoration | Call it a handoff |
| Editing Codex databases to force sidebar visibility | Use the official project-open and task-creation entries |
| Copying the whole Claude home | Export only selected Session transcripts, filtered project files, and requested skills |
