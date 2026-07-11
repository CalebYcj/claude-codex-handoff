# Codex project registration

Project files and Session transcripts are not enough to make a project visible in Codex Desktop. Open every mapped project through an official Codex entry before creating its tasks.

## Windows

Use the registered Codex deep link:

```powershell
$project = 'C:\path\to\project'
$encoded = [System.Uri]::EscapeDataString($project)
Start-Process "codex://new?path=$encoded"
```

Fallback: use **File > Open Folder** in Codex Desktop.

## macOS

Use the Codex application command:

```bash
codex app "/path/to/project"
```

If `codex` is not on `PATH`, use the app-bundled executable:

```bash
/Applications/Codex.app/Contents/Resources/codex app "/path/to/project"
```

Fallback: open the project folder from Codex Desktop.

## Verification

Confirm the project appears in the sidebar before creating or validating its tasks. Do not treat manual edits to `.codex-global-state.json`, SQLite, or session indexes as project registration.
