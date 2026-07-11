---
name: claude-codex-handoff
description: Use when a user wants Codex to take over local Claude Code projects, JSONL sessions, project context, or Claude skills on the same computer while preserving separate sessions and existing Codex state.
---

# Claude Code to Codex Handoff

## Goal

Create an inspectable same-computer handoff. Keep every selected Claude Session as a separate Codex task under the project identified by its real JSONL `cwd`. Never claim native chat synchronization.

## Start help

Always begin by offering these two routes:

1. **Automatic handoff (recommended):** inspect local Claude Code data read-only, show the project and Session inventory, wait for the user to select, then complete the handoff.
2. **Claude-assisted handoff (fallback):** when local history cannot be found or mapped confidently, generate a prompt for Claude Code and continue after the user returns Claude's path report.

Do not require Claude CLI, GUI automation, or another Claude call for Automatic handoff. Do not export or create tasks before the user selects projects or Sessions.

## Automatic handoff

1. Confirm this is the same computer and local Claude Code data exists under `~/.claude/projects`.
2. Run `python scripts/inspect_claude_sessions.py --json`.
3. Report projects and Sessions grouped by each JSONL's real `cwd`. Never infer ownership only from the escaped storage directory or prompt text.
4. Ask the user to select projects or Session IDs. “All” is valid only when the user says it explicitly.
5. Export the selection to a new directory:

   ```text
   python scripts/export_claude_handoff.py --output <dir> --json
   ```

   Add repeatable `--project-cwd <path>` or `--session-id <id>` filters. Project files and skills are opt-in through `--copy-project-files` and `--copy-skills`.
6. Verify with `python scripts/verify_claude_handoff.py <dir> --json`. Stop if `ready_for_codex_handoff` is false or `forbidden_files.total` is not zero.
7. Continue with **Create Codex projects and tasks**.

## Claude-assisted handoff

Generate a prompt adapted to the user's request using this minimum contract:

```text
Please inspect the local Claude Code project and session history relevant to this work.
Do not modify or copy any files. Return only:
- the absolute project directory (cwd)
- each relevant Session ID
- the absolute path to each local Session JSONL file
- any project files Codex should read first
If you cannot verify an item, mark it unknown instead of guessing.
```

Ask the user to paste it into local Claude Code and return Claude's reply. Validate every returned path locally. Reject missing, unreadable, remote-only, or out-of-scope paths. Show the resulting inventory and wait for the user to select before exporting. Then use the same exporter and verifier as Automatic handoff.

## Create Codex projects and tasks

1. Map every selected Session to an existing local project folder.
2. Register/open each project through Codex Desktop's official project entry; see [references/project-registration.md](references/project-registration.md).
3. Create one Codex task per selected Session. Give it the transcript path, source Session ID, project path, and this instruction:

   ```text
   Read this historical Claude transcript and the current project files. Summarize the original request, supported completed work, affected files, decisions, risks, and next step. Treat omitted tool results as unavailable evidence. Do not merge this Session with another one.
   ```

4. Verify that visible Codex task count equals selected Session count and every task is under the mapped project. Use [references/acceptance.md](references/acceptance.md).

## Safety rules

- Never inject external history into Codex SQLite, `session_index.jsonl`, or rollout files.
- Never replace `~/.codex`, login state, configuration, installation identity, or existing tasks.
- Preserve user/assistant text and safe tool/path summaries; omit full tool-result bodies that may contain secrets.
- Exclude credentials, `.env`, private keys, browser storage, `.git`, dependencies, virtual environments, sockets, and runtime files.
- Stop on malformed JSONL or multiple `cwd` values unless the user explicitly accepts the relevant recovery option shown by the script.
- Keep Sessions separate. A combined summary is optional only after all individual tasks exist.

## Limits

This release handles local Claude Code on the same computer. It does not handle Claude Web/cloud-only history, reproduce native Claude chat bubbles, resume Claude model state, or automate Claude's GUI.
