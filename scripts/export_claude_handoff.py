#!/usr/bin/env python3
import argparse
import json
from pathlib import Path

from claude_handoff_core import export_handoff


def parse_overrides(values: list[str]) -> dict[str, str]:
    result: dict[str, str] = {}
    for value in values:
        session_id, separator, path = value.partition("=")
        if not separator or not session_id.strip() or not path.strip():
            raise ValueError("--cwd-override must use SESSION_ID=PATH")
        result[session_id.strip()] = path.strip()
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Export Claude Code sessions as a Codex handoff package.")
    parser.add_argument("--claude-home", type=Path, default=Path.home() / ".claude")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--copy-project-files", action="store_true")
    parser.add_argument("--copy-skills", action="store_true")
    parser.add_argument("--session-id", action="append", default=[])
    parser.add_argument("--project-cwd", action="append", default=[])
    parser.add_argument("--cwd-override", action="append", default=[], metavar="SESSION_ID=PATH")
    parser.add_argument("--allow-malformed", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = export_handoff(
        args.claude_home,
        args.output,
        copy_project_files=args.copy_project_files,
        copy_skills=args.copy_skills,
        session_ids=args.session_id,
        project_cwds=args.project_cwd,
        cwd_overrides=parse_overrides(args.cwd_override),
        allow_malformed=args.allow_malformed,
    )
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"Handoff package: {args.output}")
        print(f"Projects: {result['counts']['projects']}")
        print(f"Sessions: {result['counts']['sessions']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
