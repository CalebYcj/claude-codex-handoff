#!/usr/bin/env python3
import argparse
import json
from pathlib import Path

from claude_handoff_core import verify_handoff


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify a Claude Code to Codex handoff package.")
    parser.add_argument("package", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    result = verify_handoff(args.package)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"Ready: {result['ready_for_codex_handoff']}")
        print(f"Projects: {result['counts']['projects']}")
        print(f"Sessions: {result['counts']['sessions']}")
        print(f"Forbidden files: {result['forbidden_files']['total']}")
    return 0 if result["ready_for_codex_handoff"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
