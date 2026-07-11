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
}
FORBIDDEN_FILES = {"auth.json", "cookies", "login data"}
PRIVATE_KEY_NAMES = {"id_rsa", "id_dsa", "id_ecdsa", "id_ed25519"}


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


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
        if isinstance(cwd, str) and cwd.strip() and cwd not in cwd_values:
            cwd_values.append(cwd)
        timestamp = row.get("timestamp")
        if isinstance(timestamp, str) and timestamp.strip():
            timestamps.append(timestamp)
        message = row.get("message")
        if not isinstance(message, dict):
            continue
        role = message.get("role")
        if role not in {"user", "assistant"}:
            continue
        text = text_from_content(message.get("content"))
        if text:
            messages.append({"role": role, "text": text})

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


def inspect_claude_home(claude_home: Path) -> dict[str, Any]:
    sessions: list[dict[str, Any]] = []
    projects_root = claude_home / "projects"
    if projects_root.is_dir():
        for path in sorted(projects_root.glob("*/*.jsonl")):
            sessions.append(read_session(path))

    grouped: dict[str, list[dict[str, Any]]] = {}
    for session in sessions:
        key = session["cwd"] or "<unknown>"
        grouped.setdefault(key, []).append(session)

    projects = [
        {
            "cwd": cwd,
            "project_key": project_key(None if cwd == "<unknown>" else cwd),
            "session_count": len(items),
            "session_ids": [item["session_id"] for item in items],
            "path_exists": cwd != "<unknown>" and Path(cwd).is_dir(),
        }
        for cwd, items in sorted(grouped.items())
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
    if lowered == ".env" or lowered.startswith(".env."):
        return True
    if lowered.startswith("singleton"):
        return True
    return lowered.endswith((".pem", ".key", ".p12", ".pfx", ".sock", ".socket", ".ipc"))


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
            if forbidden_name(name, False) or src.is_symlink():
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
        speaker = "User" if item["role"] == "user" else "Claude"
        lines.extend([f"### {speaker}", "", item["text"], ""])
    return "\n".join(lines).rstrip() + "\n"


def export_handoff(
    claude_home: Path,
    output: Path,
    copy_project_files: bool = False,
    copy_skills: bool = False,
    force: bool = False,
    session_ids: list[str] | None = None,
    project_cwds: list[str] | None = None,
    cwd_overrides: dict[str, str] | None = None,
) -> dict[str, Any]:
    inventory = inspect_claude_home(claude_home)
    selected_sessions = [dict(item) for item in inventory["sessions"]]
    if session_ids:
        wanted_ids = set(session_ids)
        selected_sessions = [item for item in selected_sessions if item["session_id"] in wanted_ids]
    overrides = cwd_overrides or {}
    known_ids = {item["session_id"] for item in selected_sessions}
    unknown_overrides = sorted(set(overrides) - known_ids)
    if unknown_overrides:
        raise ValueError(f"cwd override references an unselected Session: {', '.join(unknown_overrides)}")
    for item in selected_sessions:
        override = overrides.get(item["session_id"])
        if override:
            item["cwd"] = override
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
    if project_cwds:
        wanted_cwds = {os.path.normcase(os.path.normpath(item)) for item in project_cwds}
        selected_sessions = [
            item
            for item in selected_sessions
            if item["cwd"] and os.path.normcase(os.path.normpath(item["cwd"])) in wanted_cwds
        ]
    inventory["sessions"] = selected_sessions
    grouped: dict[str, list[dict[str, Any]]] = {}
    for item in selected_sessions:
        grouped.setdefault(item["cwd"] or "<unknown>", []).append(item)
    inventory["projects"] = [
        {
            "cwd": cwd,
            "project_key": project_key(None if cwd == "<unknown>" else cwd),
            "session_count": len(items),
            "session_ids": [item["session_id"] for item in items],
            "path_exists": cwd != "<unknown>" and Path(cwd).is_dir(),
        }
        for cwd, items in sorted(grouped.items())
    ]
    inventory["counts"] = {
        "sessions": len(inventory["sessions"]),
        "projects": len(inventory["projects"]),
    }
    if not inventory["sessions"]:
        raise RuntimeError("No Claude Code JSONL sessions matched the requested selection.")
    if output.exists() and any(output.iterdir()) and not force:
        raise FileExistsError(f"Output directory is not empty: {output}. Use --force to replace it.")
    if output.exists() and force:
        shutil.rmtree(output)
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
        relative = Path(project["sessions_path"]) / f"{session['session_id']}.md"
        target = output / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(transcript_markdown(session), encoding="utf-8", newline="\n")
        manifest_sessions.append(
            {
                key: session[key]
                for key in (
                    "session_id",
                    "cwd",
                    "storage_project",
                    "source_jsonl",
                    "started_at",
                    "updated_at",
                    "message_count",
                    "first_user",
                    "last_assistant",
                )
            }
            | {
                "project_key": project["project_key"],
                "transcript": relative.as_posix(),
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
        if forbidden_name(path.name, path.is_dir()):
            found.append(path.relative_to(root).as_posix())
    return sorted(found)


def verify_handoff(root: Path) -> dict[str, Any]:
    manifest_path = root / "manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Missing manifest: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    sessions = manifest.get("sessions", [])
    projects = manifest.get("projects", [])
    missing_transcripts = [
        item.get("transcript", "")
        for item in sessions
        if not (root / item.get("transcript", "")).is_file()
    ]
    ids = [item.get("session_id") for item in sessions]
    duplicate_ids = sorted({item for item in ids if ids.count(item) > 1})
    forbidden = find_forbidden_paths(root)
    ready = bool(sessions) and not missing_transcripts and not duplicate_ids and not forbidden
    return {
        "schema_version": manifest.get("schema_version"),
        "counts": {"sessions": len(sessions), "projects": len(projects)},
        "missing_transcripts": missing_transcripts,
        "duplicate_session_ids": duplicate_ids,
        "forbidden_files": {"total": len(forbidden), "paths": forbidden},
        "ready_for_codex_handoff": ready,
    }
