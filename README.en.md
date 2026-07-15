# Claude Code to Codex Handoff

[中文](README.md) | [English](README.en.md)

Hand off local Claude Code projects, sessions, and key context to Codex on the same computer, with separate continuation tasks under the correct projects.

This is not 1:1 native chat synchronization. It is an inspectable work handoff.

## Get started

Install and sign in to Codex, then send Codex this message:

```text
Install and use this Skill:
https://github.com/CalebYcj/claude-codex-handoff

I want Codex to take over my local Claude Code projects and sessions on this computer.
First let me choose Automatic handoff or Claude-assisted handoff. Do not merge separate Sessions or replace existing Codex data.
```

Codex will offer two routes.

### Automatic handoff (recommended)

Codex inspects local Claude Code data read-only and lists the projects and Sessions it finds. After you select what to include, Codex will:

1. Group Sessions by their real project paths.
2. Create one independent Codex continuation task per Claude Session.
3. Open the corresponding projects in Codex.
4. Verify project, task, path, and sensitive-file exclusion results.

This route does not call Claude again or spend additional Claude tokens.

### Claude-assisted handoff (fallback)

If Codex cannot locate the history or determine project ownership, it generates a short prompt for Claude Code. You then:

1. Paste the prompt into local Claude Code.
2. Ask Claude for the project directory, Session IDs, and local history file paths.
3. Return Claude's reply to Codex.

Codex reads those files and completes the handoff. This route does not require Codex to control the Claude UI or require a Claude CLI installation.

## What it can hand off

- Claude Code JSONL Sessions under local `~/.claude/projects`.
- User and Claude text plus safe tool-name and referenced-path summaries.
- Current project files; the export tools can copy them for a later cross-computer workflow.
- Selected `~/.claude/skills`, subject to compatibility review in Codex.

Project ownership comes from the JSONL `cwd`, not the escaped Claude storage directory or conversation title.

## Current boundaries

- The first release supports Claude Code → Codex on the same computer only.
- Cloud-only and Claude Web history are not supported.
- It does not recreate native Claude chat bubbles, model state, or live tool processes.
- It does not modify Codex authentication, SQLite, `session_index.jsonl`, or the whole `~/.codex` directory.
- Environment files, login data, private keys, browser storage, `.git`, `node_modules`, and virtual environments are excluded by default.
- Custom-named secrets cannot be identified with absolute certainty; review any export before sharing it.

## Validation

The current public baseline was validated on Windows with two real Claude Code projects and four independent Sessions. Codex showed two projects with two separate handoff tasks under each project, while preserving existing Codex data.

## For AI Agents

Treat [SKILL.md](SKILL.md) as the execution source of truth. Offer Automatic handoff and Claude-assisted handoff first; default to read-only inventory and wait for the user's selection. Map projects by JSONL `cwd`, create one Codex task per Session, and never modify Codex databases, authentication, or existing tasks.

## Install

The simplest option is to give this repository URL directly to Codex. You can also place the repository at:

- Windows: `%USERPROFILE%\.codex\skills\claude-codex-handoff`
- macOS: `~/.codex/skills/claude-codex-handoff`

Ordinary users do not need to run the scripts manually. For audits or development, read [SKILL.md](SKILL.md), the [acceptance criteria](references/acceptance.md), and the [project registration notes](references/project-registration.md).

## License

MIT
