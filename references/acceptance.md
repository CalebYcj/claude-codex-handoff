# Acceptance checklist

Declare success only when all applicable checks pass:

- The inventory reports the expected selected project and Session counts.
- Every selected Claude Session has one unique Markdown transcript.
- Every manifest project maps to one existing target folder.
- Every target project is visible in Codex Desktop.
- Every selected Session has one separate Codex task under the mapped project.
- The Codex task contains the source Session ID and a usable Key Context summary.
- Task project paths match the JSONL `cwd` mapping or the documented cross-machine replacement path.
- `verify_claude_handoff.py` reports `ready_for_codex_handoff: true`.
- `forbidden_files.total` is zero.
- Existing Codex tasks, login state, settings, and databases remain intact.

Do not claim the following:

- Exact Claude chat bubble reconstruction.
- Continued execution by the original Claude model.
- Cloud synchronization between Claude and Codex.
- Automatic support for Claude Web or cloud-only sessions.
- Perfect portability of OS-specific dependencies, absolute paths, or tool state.
