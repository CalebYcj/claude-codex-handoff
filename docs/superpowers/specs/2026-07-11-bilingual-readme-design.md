# Bilingual README Design

## Scope

Apply one public-documentation structure to `claude-codex-handoff` and `codex-rehome`. Do not change migration behavior, scripts, package formats, or acceptance logic.

## Language Structure

- `README.md` is the concise Chinese default page.
- `README.en.md` is the standalone English page.
- Both pages begin with a visible `中文 | English` language switch.
- Do not repeat a full English overview at the bottom of the Chinese page.
- Keep agent-facing workflow instructions in `SKILL.md` in concise English so different agents can load one source of truth.

## Claude Codex Handoff

Reduce the Chinese README to the product promise, a copyable Codex prompt, supported inputs, boundaries, validation status, installation, and links to technical references. Move the current English content into `README.en.md` and expand it only enough to match the Chinese page.

The public wording must call the result a handoff, not native chat synchronization. It must explain that local Claude Code sessions become separate Codex continuation tasks grouped by the JSONL `cwd` project path.

The first release supports same-computer handoff only. Its start help must offer two routes:

1. **Automatic handoff (recommended):** Codex inspects local Claude Code projects and Sessions read-only, lists them, waits for the user to select, then creates separate Codex continuation tasks and verifies the result.
2. **Claude-assisted handoff (fallback):** when Codex cannot locate or identify the local history, Codex generates a short prompt for the user to paste into Claude Code. Claude returns the real project path, Session IDs, and local history file paths. The user gives that response back to Codex, which completes the handoff.

Do not make Claude CLI or GUI automation a requirement. Do not consume Claude tokens in the recommended route. User selection remains mandatory before export or task creation.

## Codex Rehome

Keep the Chinese README as the default entry for ordinary users. Move English explanations, English quick start, architecture lessons, detailed feature descriptions, and English search-oriented text into `README.en.md`. Preserve concise Chinese instructions for old computer, transfer, new computer, reinstall, limits, and links to detailed documentation.

The English page must cover Windows to Mac, Mac to Windows, Windows to Windows, Mac to Mac, and operating-system reinstall backup. It must retain the merge-safe restore boundary and the need to reopen/register restored project folders in Codex Desktop.

## Verification

- Confirm every relative link resolves.
- Confirm each README links to its language counterpart.
- Confirm no migration command or safety boundary is lost.
- Confirm both handoff routes are present in the Chinese README, English README, and `SKILL.md`.
- Confirm the recommended route requires a user selection before writing or creating tasks.
- Run the existing test suites in both repositories.
- Review rendered GitHub pages after pushing.
