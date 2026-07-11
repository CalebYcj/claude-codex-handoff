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

## Codex Rehome

Keep the Chinese README as the default entry for ordinary users. Move English explanations, English quick start, architecture lessons, detailed feature descriptions, and English search-oriented text into `README.en.md`. Preserve concise Chinese instructions for old computer, transfer, new computer, reinstall, limits, and links to detailed documentation.

The English page must cover Windows to Mac, Mac to Windows, Windows to Windows, Mac to Mac, and operating-system reinstall backup. It must retain the merge-safe restore boundary and the need to reopen/register restored project folders in Codex Desktop.

## Verification

- Confirm every relative link resolves.
- Confirm each README links to its language counterpart.
- Confirm no migration command or safety boundary is lost.
- Run the existing test suites in both repositories.
- Review rendered GitHub pages after pushing.

