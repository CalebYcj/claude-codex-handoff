from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import shutil
from pathlib import Path
from typing import Any


SCHEMA_VERSION = 1
FORBIDDEN_DIRS = {
    ".git",
    "node_modules",
    ".venv",
    "venv",
    "__pycache__",
    "local storage",
    "session storage",
    ".aws",
    ".ssh",
    ".gnupg",
    ".azure",
    ".kube",
    ".docker",
    ".direnv",
}
FORBIDDEN_FILES = {
    "auth.json",
    "cookies",
    "login data",
    ".npmrc",
    ".netrc",
    ".pypirc",
    ".yarnrc",
    ".yarnrc.yml",
    ".envrc",
    ".git-credentials",
    "credentials",
    "credentials.json",
    "secret.json",
    "secrets.json",
}
PRIVATE_KEY_NAMES = {"id_rsa", "id_dsa", "id_ecdsa", "id_ed25519"}


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def canonicalize_cwd(value: str) -> str:
    return str(Path(value).expanduser().resolve(strict=False))


def path_identity(value: str) -> str:
    return os.path.normcase(os.path.normpath(canonicalize_cwd(value)))


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def safe_package_path(root: Path, relative: str) -> Path:
    candidate = Path(relative)
    if candidate.is_absolute():
        raise ValueError(f"Package path must be relative: {relative}")
    resolved_root = root.resolve()
    resolved = (resolved_root / candidate).resolve()
    if not resolved.is_relative_to(resolved_root):
        raise ValueError(f"Package path escapes package root: {relative}")
    return resolved


def text_from_content(content: Any) -> str:
    if isinstance(content, str):
        return content.strip()
    if not isinstance(content, list):
        return ""
    chunks: list[str] = []
    for part in content:
        if not isinstance(part, dict) or part.get("type") != "text":
            continue
        text = part.get("text")
        if isinstance(text, str) and text.strip():
            chunks.append(text.strip())
    return "\n".join(chunks)


def message_entries(role: str, content: Any) -> list[dict[str, str]]:
    if isinstance(content, str):
        return [{"role": role, "text": content.strip()}] if content.strip() else []
    if not isinstance(content, list):
        return []
    entries: list[dict[str, str]] = []
    for part in content:
        if not isinstance(part, dict):
            continue
        part_type = part.get("type")
        if part_type == "text":
            text = part.get("text")
            if isinstance(text, str) and text.strip():
                entries.append({"role": role, "text": text.strip()})
        elif part_type == "tool_use":
            name = str(part.get("name") or "unknown")
            tool_input = part.get("input")
            path = ""
            if isinstance(tool_input, dict):
                candidate = tool_input.get("file_path") or tool_input.get("path") or tool_input.get("notebook_path")
                if isinstance(candidate, str):
                    path = candidate
            suffix = f"; path: {path}" if path else ""
            entries.append({"role": "tool", "text": f"Tool call: {name}{suffix}"})
        elif part_type == "tool_result":
            entries.append({"role": "tool", "text": "Tool result content omitted for safety."})
    return entries


def read_session(path: Path) -> dict[str, Any]:
    messages: list[dict[str, str]] = []
    cwd_values: list[str] = []
    timestamps: list[str] = []
    session_id = path.stem
    malformed_lines = 0

    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            malformed_lines += 1
            continue
        if not isinstance(row, dict):
            continue
        if isinstance(row.get("sessionId"), str) and row["sessionId"].strip():
            session_id = row["sessionId"].strip()
        cwd = row.get("cwd")
        if isinstance(cwd, str) and cwd.strip():
            normalized_cwd = canonicalize_cwd(cwd)
            if path_identity(normalized_cwd) not in {path_identity(item) for item in cwd_values}:
                cwd_values.append(normalized_cwd)
        timestamp = row.get("timestamp")
        if isinstance(timestamp, str) and timestamp.strip():
            timestamps.append(timestamp)
        message = row.get("message")
        if not isinstance(message, dict):
            continue
        role = message.get("role")
        if role not in {"user", "assistant"}:
            continue
        messages.extend(message_entries(role, message.get("content")))

    cwd = cwd_values[0] if cwd_values else None
    first_user = next((item["text"] for item in messages if item["role"] == "user"), "")
    last_assistant = next(
        (item["text"] for item in reversed(messages) if item["role"] == "assistant"),
        "",
    )
    return {
        "session_id": session_id,
        "cwd": cwd,
        "cwd_values": cwd_values,
        "storage_project": path.parent.name,
        "source_jsonl": str(path),
        "started_at": min(timestamps) if timestamps else None,
        "updated_at": max(timestamps) if timestamps else None,
        "message_count": len(messages),
        "malformed_lines": malformed_lines,
        "first_user": first_user,
        "last_assistant": last_assistant,
        "messages": messages,
    }


def project_key(cwd: str | None) -> str:
    raw = cwd or "unknown-project"
    name = Path(raw).name or "project"
    slug = re.sub(r"[^a-zA-Z0-9._-]+", "-", name).strip("-.").lower() or "project"
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()[:8]
    return f"{slug}-{digest}"


def safe_session_filename(session_id: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9._-]+", "-", session_id).strip("-.").lower()
    slug = (slug[:40] or "session")
    digest = hashlib.sha256(session_id.encode("utf-8")).hexdigest()[:12]
    return f"{slug}-{digest}.md"


def inspect_claude_home(claude_home: Path) -> dict[str, Any]:
    sessions: list[dict[str, Any]] = []
    projects_root = claude_home / "projects"
    if projects_root.is_dir():
        for path in sorted(projects_root.glob("*/*.jsonl")):
            sessions.append(read_session(path))

    grouped: dict[str, list[dict[str, Any]]] = {}
    display_cwds: dict[str, str] = {}
    for session in sessions:
        key = path_identity(session["cwd"]) if session["cwd"] else "<unknown>"
        display_cwds.setdefault(key, session["cwd"] or "<unknown>")
        grouped.setdefault(key, []).append(session)

    projects = [
        {
            "cwd": cwd,
            "project_key": project_key(None if cwd == "<unknown>" else cwd),
            "session_count": len(items),
            "session_ids": [item["session_id"] for item in items],
            "path_exists": cwd != "<unknown>" and Path(cwd).is_dir(),
        }
        for identity, items in sorted(grouped.items())
        for cwd in [display_cwds[identity]]
    ]
    warnings: list[str] = []
    if not projects_root.is_dir():
        warnings.append(f"Claude projects directory not found: {projects_root}")
    if any(item["cwd"] is None for item in sessions):
        warnings.append("One or more sessions have no cwd and cannot be assigned automatically.")
    if any(len(item["cwd_values"]) > 1 for item in sessions):
        warnings.append("One or more sessions contain multiple cwd values; the first value was used.")

    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": now_iso(),
        "claude_home": str(claude_home),
        "counts": {"sessions": len(sessions), "projects": len(projects)},
        "projects": projects,
        "sessions": sessions,
        "warnings": warnings,
    }


def forbidden_name(name: str, is_dir: bool) -> bool:
    lowered = name.lower()
    if is_dir:
        return lowered in FORBIDDEN_DIRS or lowered.startswith("singleton")
    if lowered in FORBIDDEN_FILES or lowered in PRIVATE_KEY_NAMES:
        return True
    if lowered.startswith(("cookies", "login data", "service-account", "firebase-adminsdk")):
        return True
    if lowered == ".env" or lowered.startswith(".env."):
        return True
    if lowered.startswith("singleton"):
        return True
    return lowered.endswith((".pem", ".key", ".ppk", ".p12", ".pfx", ".sock", ".socket", ".ipc"))


def contains_private_key(path: Path) -> bool:
    try:
        with path.open("rb") as handle:
            sample = handle.read(256 * 1024)
    except OSError:
        return True
    upper = sample.upper()
    return (b"-----BEGIN " in upper and b"PRIVATE KEY" in upper) or b"PUTTY-USER-KEY-FILE-" in upper


def copy_filtered_tree(source: Path, destination: Path) -> int:
    copied = 0
    for root, dirs, files in os.walk(source, followlinks=False):
        root_path = Path(root)
        dirs[:] = [
            name
            for name in dirs
            if not forbidden_name(name, True) and not (root_path / name).is_symlink()
        ]
        relative = root_path.relative_to(source)
        target_root = destination / relative
        target_root.mkdir(parents=True, exist_ok=True)
        for name in files:
            src = root_path / name
            if forbidden_name(name, False) or src.is_symlink() or contains_private_key(src):
                continue
            dst = target_root / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            copied += 1
    return copied


def transcript_markdown(session: dict[str, Any]) -> str:
    lines = [
        f"# Claude Session {session['session_id']}",
        "",
        f"- Claude Session ID: `{session['session_id']}`",
        f"- Project cwd: `{session['cwd'] or '<unknown>'}`",
        f"- Started: `{session['started_at'] or 'unknown'}`",
        f"- Updated: `{session['updated_at'] or 'unknown'}`",
        "",
        "## Conversation",
        "",
    ]
    for item in session["messages"]:
        speaker = {"user": "User", "assistant": "Claude", "tool": "Claude tool"}.get(item["role"], "Record")
        lines.extend([f"### {speaker}", "", item["text"], ""])
    return "\n".join(lines).rstrip() + "\n"


def export_handoff(
    claude_home: Path,
    output: Path,
    copy_project_files: bool = False,
    copy_skills: bool = False,
    session_ids: list[str] | None = None,
    project_cwds: list[str] | None = None,
    cwd_overrides: dict[str, str] | None = None,
    allow_malformed: bool = False,
) -> dict[str, Any]:
    inventory = inspect_claude_home(claude_home)
    selected_sessions = [dict(item) for item in inventory["sessions"]]
    if session_ids:
        wanted_ids = set(session_ids)
        known_ids_all = {item["session_id"] for item in selected_sessions}
        unknown_ids = sorted(wanted_ids - known_ids_all)
        if unknown_ids:
            raise ValueError(f"Unknown Claude Session ID: {', '.join(unknown_ids)}")
        selected_sessions = [item for item in selected_sessions if item["session_id"] in wanted_ids]
    overrides = cwd_overrides or {}
    known_ids = {item["session_id"] for item in selected_sessions}
    unknown_overrides = sorted(set(overrides) - known_ids)
    if unknown_overrides:
        raise ValueError(f"cwd override references an unselected Session: {', '.join(unknown_overrides)}")
    for item in selected_sessions:
        override = overrides.get(item["session_id"])
        if override:
            item["cwd"] = canonicalize_cwd(override)
            item["cwd_override_applied"] = True
    unresolved = [
        item["session_id"]
        for item in selected_sessions
        if len(item["cwd_values"]) > 1 and item["session_id"] not in overrides
    ]
    if unresolved:
        raise ValueError(
            "Selected Session has multiple cwd values; provide --cwd-override SESSION_ID=PATH: "
            + ", ".join(unresolved)
        )
    missing_cwd = [item["session_id"] for item in selected_sessions if not item["cwd"]]
    if missing_cwd:
        raise ValueError(
            "Selected Session has no cwd; provide --cwd-override SESSION_ID=PATH: "
            + ", ".join(missing_cwd)
        )
    malformed = [item["session_id"] for item in selected_sessions if item["malformed_lines"]]
    if malformed and not allow_malformed:
        raise ValueError(
            "Selected Session contains malformed JSONL lines; inspect it or pass --allow-malformed: "
            + ", ".join(malformed)
        )
    if project_cwds:
        wanted_cwds = {path_identity(item) for item in project_cwds}
        known_cwds = {path_identity(item["cwd"]) for item in selected_sessions if item["cwd"]}
        unknown_cwds = sorted(wanted_cwds - known_cwds)
        if unknown_cwds:
            raise ValueError(f"Unknown Claude project cwd: {', '.join(unknown_cwds)}")
        selected_sessions = [
            item
            for item in selected_sessions
            if item["cwd"] and path_identity(item["cwd"]) in wanted_cwds
        ]
    inventory["sessions"] = selected_sessions
    grouped: dict[str, list[dict[str, Any]]] = {}
    display_cwds: dict[str, str] = {}
    for item in selected_sessions:
        identity = path_identity(item["cwd"])
        display_cwds.setdefault(identity, item["cwd"])
        grouped.setdefault(identity, []).append(item)
    inventory["projects"] = [
        {
            "cwd": cwd,
            "project_key": project_key(None if cwd == "<unknown>" else cwd),
            "session_count": len(items),
            "session_ids": [item["session_id"] for item in items],
            "path_exists": cwd != "<unknown>" and Path(cwd).is_dir(),
        }
        for identity, items in sorted(grouped.items())
        for cwd in [display_cwds[identity]]
    ]
    inventory["counts"] = {
        "sessions": len(inventory["sessions"]),
        "projects": len(inventory["projects"]),
    }
    if not inventory["sessions"]:
        raise RuntimeError("No Claude Code JSONL sessions matched the requested selection.")
    selected_ids = [item["session_id"] for item in inventory["sessions"]]
    duplicate_selected_ids = sorted({item for item in selected_ids if selected_ids.count(item) > 1})
    if duplicate_selected_ids:
        raise ValueError(f"Duplicate Claude Session ID: {', '.join(duplicate_selected_ids)}")
    output_resolved = output.resolve()
    claude_home_resolved = claude_home.resolve()
    if output_resolved == claude_home_resolved or output_resolved.is_relative_to(claude_home_resolved):
        raise ValueError(f"Output directory cannot be inside Claude home: {output}")
    if copy_project_files:
        for item in inventory["projects"]:
            source_resolved = Path(item["cwd"]).resolve()
            if not source_resolved.is_dir():
                raise FileNotFoundError(f"Selected project does not exist: {item['cwd']}")
            if output_resolved == source_resolved or output_resolved.is_relative_to(source_resolved):
                raise ValueError(f"Output directory cannot be inside a copied project: {output}")
    if output.exists() and any(output.iterdir()):
        raise FileExistsError(f"Output directory is not empty: {output}")
    output.mkdir(parents=True, exist_ok=True)

    manifest_projects: list[dict[str, Any]] = []
    project_map: dict[str, dict[str, Any]] = {}
    for project in inventory["projects"]:
        cwd = project["cwd"]
        key = project["project_key"]
        base = Path("projects") / key
        entry = {
            **project,
            "sessions_path": (base / "sessions").as_posix(),
            "files_path": (base / "files").as_posix() if copy_project_files else None,
            "copied_file_count": 0,
        }
        if copy_project_files and cwd != "<unknown>" and Path(cwd).is_dir():
            entry["copied_file_count"] = copy_filtered_tree(Path(cwd), output / base / "files")
        project_map[cwd] = entry
        manifest_projects.append(entry)

    manifest_sessions: list[dict[str, Any]] = []
    for session in inventory["sessions"]:
        cwd = session["cwd"] or "<unknown>"
        project = project_map[cwd]
        relative = Path(project["sessions_path"]) / safe_session_filename(session["session_id"])
        target = safe_package_path(output, relative.as_posix())
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(transcript_markdown(session), encoding="utf-8", newline="\n")
        manifest_sessions.append(
            {
                key: session[key]
                for key in (
                    "session_id",
                    "cwd",
                    "storage_project",
                    "started_at",
                    "updated_at",
                    "message_count",
                    "malformed_lines",
                    "first_user",
                    "last_assistant",
                )
            }
            | {
                "project_key": project["project_key"],
                "transcript": relative.as_posix(),
                "transcript_sha256": sha256_file(target),
                "source_jsonl": Path(session["source_jsonl"]).relative_to(claude_home).as_posix(),
                "cwd_override_applied": session.get("cwd_override_applied", False),
            }
        )

    copied_skills = 0
    skills_source = claude_home / "skills"
    if copy_skills and skills_source.is_dir():
        copied_skills = copy_filtered_tree(skills_source, output / "claude-skills")

    manifest = {
        "schema_version": SCHEMA_VERSION,
        "generated_at": now_iso(),
        "source": "Claude Code local JSONL",
        "handoff_type": "historical-context-not-native-sync",
        "counts": {
            **inventory["counts"],
            "copied_project_files": sum(item["copied_file_count"] for item in manifest_projects),
            "copied_skill_files": copied_skills,
        },
        "projects": manifest_projects,
        "sessions": manifest_sessions,
        "warnings": inventory["warnings"],
        "allow_malformed": allow_malformed,
        "exclusions": [
            "auth.json",
            ".env and .env.*",
            "private keys",
            "Cookies and Login Data",
            "Local Storage and Session Storage",
            ".git",
            "node_modules",
            ".venv and venv",
            "socket, IPC, and Singleton runtime files",
        ],
    }
    (output / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return manifest


def find_forbidden_paths(root: Path) -> list[str]:
    found: list[str] = []
    for path in root.rglob("*"):
        if forbidden_name(path.name, path.is_dir()) or (path.is_file() and contains_private_key(path)):
            found.append(path.relative_to(root).as_posix())
    return sorted(found)


def verify_handoff(root: Path) -> dict[str, Any]:
    manifest_path = root / "manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Missing manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    sessions = manifest.get("sessions", [])
    projects = manifest.get("projects", [])
    contract_errors: list[str] = []
    if manifest.get("schema_version") != SCHEMA_VERSION:
        contract_errors.append("unsupported schema_version")
    declared_counts = manifest.get("counts", {})
    if declared_counts.get("sessions") != len(sessions):
        contract_errors.append("session count does not match manifest")
    if declared_counts.get("projects") != len(projects):
        contract_errors.append("project count does not match manifest")
    project_keys = [item.get("project_key") for item in projects]
    if any(not isinstance(item, str) or not item for item in project_keys):
        contract_errors.append("project_key must be a non-empty string")
    if len(project_keys) != len(set(project_keys)):
        contract_errors.append("duplicate project_key")
    for project in projects:
        for field in ("sessions_path", "files_path"):
            relative = project.get(field)
            if relative:
                try:
                    safe_package_path(root, relative)
                except ValueError as error:
                    contract_errors.append(str(error))
        key = project.get("project_key")
        linked_sessions = [item for item in sessions if item.get("project_key") == key]
        linked_ids = [item.get("session_id") for item in linked_sessions]
        if project.get("session_count") != len(linked_sessions):
            contract_errors.append(f"session_count mismatch for project {key}")
        if project.get("session_ids") != linked_ids:
            contract_errors.append(f"session_ids mismatch for project {key}")
        sessions_path = project.get("sessions_path")
        if isinstance(sessions_path, str):
            for session in linked_sessions:
                if Path(session.get("transcript", "")).parent.as_posix() != Path(sessions_path).as_posix():
                    contract_errors.append(f"transcript path mismatch for project {key}")
                    break
        files_path = project.get("files_path")
        if files_path:
            try:
                files_root = safe_package_path(root, files_path)
                if not files_root.is_dir():
                    contract_errors.append(f"missing copied project files for {key}")
                else:
                    actual_count = sum(1 for path in files_root.rglob("*") if path.is_file())
                    if project.get("copied_file_count") != actual_count:
                        contract_errors.append(f"copied_file_count mismatch for project {key}")
            except ValueError:
                pass
    missing_transcripts: list[str] = []
    checksum_errors: list[str] = []
    for item in sessions:
        relative = item.get("transcript", "")
        try:
            transcript = safe_package_path(root, relative)
        except ValueError as error:
            contract_errors.append(str(error))
            continue
        if not transcript.is_file():
            missing_transcripts.append(relative)
            continue
        if item.get("transcript_sha256") != sha256_file(transcript):
            checksum_errors.append(relative)
        if item.get("project_key") not in project_keys:
            contract_errors.append(f"unknown project_key for Session {item.get('session_id')}")
        if item.get("malformed_lines", 0) and not manifest.get("allow_malformed", False):
            contract_errors.append(f"malformed Session was not explicitly allowed: {item.get('session_id')}")
    ids = [item.get("session_id") for item in sessions]
    if any(not isinstance(item, str) or not item for item in ids):
        contract_errors.append("session_id must be a non-empty string")
    duplicate_ids = sorted({item for item in ids if ids.count(item) > 1})
    forbidden = find_forbidden_paths(root)
    ready = bool(sessions) and not missing_transcripts and not checksum_errors and not duplicate_ids and not forbidden and not contract_errors
    return {
        "schema_version": manifest.get("schema_version"),
        "counts": {"sessions": len(sessions), "projects": len(projects)},
        "missing_transcripts": missing_transcripts,
        "duplicate_session_ids": duplicate_ids,
        "checksum_errors": checksum_errors,
        "contract_errors": contract_errors,
        "forbidden_files": {"total": len(forbidden), "paths": forbidden},
        "ready_for_codex_handoff": ready,
    }
