import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
INSPECT = ROOT / "scripts" / "inspect_claude_sessions.py"
EXPORT = ROOT / "scripts" / "export_claude_handoff.py"
VERIFY = ROOT / "scripts" / "verify_claude_handoff.py"


def write_session(path: Path, cwd: Path, session_id: str, prompt: str, reply: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = [
        {
            "type": "user",
            "sessionId": session_id,
            "cwd": str(cwd),
            "timestamp": "2026-07-11T10:00:00.000Z",
            "message": {"role": "user", "content": prompt},
        },
        {
            "type": "assistant",
            "sessionId": session_id,
            "cwd": str(cwd),
            "timestamp": "2026-07-11T10:01:00.000Z",
            "message": {
                "role": "assistant",
                "content": [{"type": "text", "text": reply}],
            },
        },
    ]
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf-8",
    )


class HandoffScriptsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.claude_home = self.root / ".claude"
        self.project_a = self.root / "Project A"
        self.project_b = self.root / "Project B"
        self.project_a.mkdir()
        self.project_b.mkdir()

        global_skill = self.claude_home / "skills" / "sample-skill"
        global_skill.mkdir(parents=True)
        (global_skill / "SKILL.md").write_text(
            "---\nname: sample-skill\ndescription: test\n---\n",
            encoding="utf-8",
        )

        (self.project_a / "README.md").write_text("project a\n", encoding="utf-8")
        (self.project_a / ".env").write_text("SECRET=1\n", encoding="utf-8")
        (self.project_a / "node_modules").mkdir()
        (self.project_a / "node_modules" / "package.js").write_text("x", encoding="utf-8")
        (self.project_a / ".git").mkdir()
        (self.project_a / ".git" / "config").write_text("x", encoding="utf-8")
        (self.project_a / "id_rsa").write_text("PRIVATE", encoding="utf-8")

        # Session two is deliberately stored under a misleading folder. The
        # JSONL cwd must win when assigning it to a project.
        write_session(
            self.claude_home / "projects" / "storage-a" / "session-one.jsonl",
            self.project_a,
            "session-one",
            "Create the project context.",
            "Created PROJECT_KEY_CONTEXT.md.",
        )
        write_session(
            self.claude_home / "projects" / "misleading-storage" / "session-two.jsonl",
            self.project_a,
            "session-two",
            "Continue the same project.",
            "Created SESSION_2_FOLLOWUP.md.",
        )
        write_session(
            self.claude_home / "projects" / "storage-b" / "session-three.jsonl",
            self.project_b,
            "session-three",
            "Validate local access.",
            "Read README.md successfully.",
        )

    def tearDown(self) -> None:
        self.temp.cleanup()

    def run_json(self, *args: str) -> dict:
        completed = subprocess.run(
            [sys.executable, *args],
            check=True,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        return json.loads(completed.stdout)

    def test_inventory_keeps_sessions_separate_and_groups_by_jsonl_cwd(self) -> None:
        result = self.run_json(
            str(INSPECT),
            "--claude-home",
            str(self.claude_home),
            "--json",
        )

        self.assertEqual(result["counts"]["sessions"], 3)
        self.assertEqual(result["counts"]["projects"], 2)
        grouped = {item["cwd"]: item["session_count"] for item in result["projects"]}
        self.assertEqual(grouped[str(self.project_a)], 2)
        self.assertEqual(grouped[str(self.project_b)], 1)
        second = next(item for item in result["sessions"] if item["session_id"] == "session-two")
        self.assertEqual(second["cwd"], str(self.project_a))
        self.assertEqual(second["storage_project"], "misleading-storage")

    def test_export_writes_one_transcript_per_session_and_filters_project_files(self) -> None:
        output = self.root / "handoff"
        result = self.run_json(
            str(EXPORT),
            "--claude-home",
            str(self.claude_home),
            "--output",
            str(output),
            "--copy-project-files",
            "--copy-skills",
            "--json",
        )

        self.assertEqual(result["counts"]["sessions"], 3)
        manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(len(manifest["sessions"]), 3)
        transcript_paths = [output / item["transcript"] for item in manifest["sessions"]]
        self.assertEqual(len(set(transcript_paths)), 3)
        for transcript in transcript_paths:
            self.assertTrue(transcript.is_file())
            self.assertIn("Claude Session ID", transcript.read_text(encoding="utf-8"))

        copied_a = output / manifest["projects"][0]["files_path"]
        if manifest["projects"][0]["cwd"] != str(self.project_a):
            copied_a = output / manifest["projects"][1]["files_path"]
        self.assertTrue((copied_a / "README.md").is_file())
        self.assertFalse((copied_a / ".env").exists())
        self.assertFalse((copied_a / "node_modules").exists())
        self.assertFalse((copied_a / ".git").exists())
        self.assertFalse((copied_a / "id_rsa").exists())
        self.assertTrue((output / "claude-skills" / "sample-skill" / "SKILL.md").is_file())

        verification = self.run_json(str(VERIFY), str(output), "--json")
        self.assertEqual(verification["counts"]["sessions"], 3)
        self.assertEqual(verification["counts"]["projects"], 2)
        self.assertEqual(verification["forbidden_files"]["total"], 0)
        self.assertTrue(verification["ready_for_codex_handoff"])

    def test_export_can_select_one_session_or_one_project(self) -> None:
        one_session = self.root / "one-session"
        session_result = self.run_json(
            str(EXPORT),
            "--claude-home",
            str(self.claude_home),
            "--output",
            str(one_session),
            "--session-id",
            "session-two",
            "--json",
        )
        self.assertEqual(session_result["counts"]["sessions"], 1)
        self.assertEqual(session_result["sessions"][0]["session_id"], "session-two")

        one_project = self.root / "one-project"
        project_result = self.run_json(
            str(EXPORT),
            "--claude-home",
            str(self.claude_home),
            "--output",
            str(one_project),
            "--project-cwd",
            str(self.project_a),
            "--json",
        )
        self.assertEqual(project_result["counts"]["projects"], 1)
        self.assertEqual(project_result["counts"]["sessions"], 2)

    def test_multiple_cwd_session_requires_explicit_override(self) -> None:
        conflict = self.claude_home / "projects" / "conflict" / "session-conflict.jsonl"
        conflict.parent.mkdir(parents=True)
        rows = [
            {
                "sessionId": "session-conflict",
                "cwd": str(self.project_a),
                "timestamp": "2026-07-11T10:00:00.000Z",
                "message": {"role": "user", "content": "Start here."},
            },
            {
                "sessionId": "session-conflict",
                "cwd": str(self.project_b),
                "timestamp": "2026-07-11T10:01:00.000Z",
                "message": {"role": "assistant", "content": "Moved workspaces."},
            },
        ]
        conflict.write_text(
            "".join(json.dumps(row) + "\n" for row in rows),
            encoding="utf-8",
        )

        failed = subprocess.run(
            [
                sys.executable,
                str(EXPORT),
                "--claude-home",
                str(self.claude_home),
                "--output",
                str(self.root / "conflict-failed"),
                "--session-id",
                "session-conflict",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("multiple cwd", failed.stderr.lower())

        resolved = self.run_json(
            str(EXPORT),
            "--claude-home",
            str(self.claude_home),
            "--output",
            str(self.root / "conflict-resolved"),
            "--session-id",
            "session-conflict",
            "--cwd-override",
            f"session-conflict={self.project_b}",
            "--json",
        )
        self.assertEqual(resolved["sessions"][0]["cwd"], str(self.project_b))


if __name__ == "__main__":
    unittest.main()
