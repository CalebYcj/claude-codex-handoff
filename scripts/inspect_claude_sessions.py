#!/usr/bin/env python3
import argparse
import json
from pathlib import Path

from claude_handoff_core import inspect_claude_home


def main() -> int:
    parser = argparse.ArgumentParser(description="Inventory local Claude Code projects and JSONL sessions.")
    parser.add_argument("--claude-home", type=Path, default=Path.home() / ".claude")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = inspect_claude_home(args.claude_home)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"Projects: {result['counts']['projects']}")
        print(f"Sessions: {result['counts']['sessions']}")
        for project in result["projects"]:
            print(f"- {project['cwd']}: {project['session_count']} session(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
