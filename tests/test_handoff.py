import json
import os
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

    def test_refuses_nonempty_output_and_output_inside_copied_project(self) -> None:
        nonempty = self.root / "nonempty"
        nonempty.mkdir()
        marker = nonempty / "keep.txt"
        marker.write_text("keep", encoding="utf-8")
        failed = subprocess.run(
            [sys.executable, str(EXPORT), "--claude-home", str(self.claude_home), "--output", str(nonempty)],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertNotEqual(failed.returncode, 0)
        self.assertEqual(marker.read_text(encoding="utf-8"), "keep")

        nested = self.project_a / "claude-handoff"
        nested_failed = subprocess.run(
            [
                sys.executable,
                str(EXPORT),
                "--claude-home",
                str(self.claude_home),
                "--output",
                str(nested),
                "--project-cwd",
                str(self.project_a),
                "--copy-project-files",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertNotEqual(nested_failed.returncode, 0)
        self.assertIn("inside", nested_failed.stderr.lower())

    def test_untrusted_session_id_cannot_escape_package(self) -> None:
        hostile = self.claude_home / "projects" / "hostile" / "hostile.jsonl"
        write_session(hostile, self.project_a, "../../outside", "Hello", "World")
        output = self.root / "hostile-output"
        result = self.run_json(
            str(EXPORT),
            "--claude-home",
            str(self.claude_home),
            "--output",
            str(output),
            "--session-id",
            "../../outside",
            "--json",
        )
        transcript = output / result["sessions"][0]["transcript"]
        self.assertTrue(transcript.is_file())
        self.assertTrue(transcript.resolve().is_relative_to(output.resolve()))
        self.assertFalse((self.root / "outside.md").exists())

    def test_filters_common_credential_paths_and_private_key_content(self) -> None:
        (self.project_a / ".npmrc").write_text("//registry/:_authToken=secret", encoding="utf-8")
        (self.project_a / ".netrc").write_text("machine example login x password y", encoding="utf-8")
        (self.project_a / ".envrc").write_text("export TOKEN=secret", encoding="utf-8")
        (self.project_a / ".git-credentials").write_text("https://user:token@example.com", encoding="utf-8")
        aws = self.project_a / ".aws"
        aws.mkdir()
        (aws / "credentials").write_text("secret", encoding="utf-8")
        docker = self.project_a / ".docker"
        docker.mkdir()
        (docker / "config.json").write_text('{"auths":{"example":{"auth":"secret"}}}', encoding="utf-8")
        (self.project_a / "custom-secret.txt").write_text(
            "-----BEGIN PRIVATE KEY-----\nsecret\n-----END PRIVATE KEY-----",
            encoding="utf-8",
        )
        (self.project_a / "ec-secret.txt").write_text(
            "-----BEGIN EC PRIVATE KEY-----\nsecret\n-----END EC PRIVATE KEY-----",
            encoding="utf-8",
        )
        (self.project_a / "encrypted-secret.txt").write_text(
            "-----BEGIN ENCRYPTED PRIVATE KEY-----\nsecret\n-----END ENCRYPTED PRIVATE KEY-----",
            encoding="utf-8",
        )
        (self.project_a / "putty-secret.ppk").write_text(
            "PuTTY-User-Key-File-3: ssh-rsa\nEncryption: none\nPrivate-Lines: 1\nsecret",
            encoding="utf-8",
        )
        output = self.root / "credential-output"
        result = self.run_json(
            str(EXPORT),
            "--claude-home",
            str(self.claude_home),
            "--output",
            str(output),
            "--project-cwd",
            str(self.project_a),
            "--copy-project-files",
            "--json",
        )
        files_root = output / result["projects"][0]["files_path"]
        self.assertFalse((files_root / ".npmrc").exists())
        self.assertFalse((files_root / ".netrc").exists())
        self.assertFalse((files_root / ".envrc").exists())
        self.assertFalse((files_root / ".git-credentials").exists())
        self.assertFalse((files_root / ".aws").exists())
        self.assertFalse((files_root / ".docker").exists())
        self.assertFalse((files_root / "custom-secret.txt").exists())
        self.assertFalse((files_root / "ec-secret.txt").exists())
        self.assertFalse((files_root / "encrypted-secret.txt").exists())
        self.assertFalse((files_root / "putty-secret.ppk").exists())

    def test_copy_project_files_requires_existing_source_directory(self) -> None:
        missing_project = self.root / "missing-project"
        write_session(
            self.claude_home / "projects" / "missing-project" / "missing-project.jsonl",
            missing_project,
            "missing-project",
            "Use missing project",
            "Done",
        )
        failed = subprocess.run(
            [
                sys.executable,
                str(EXPORT),
                "--claude-home",
                str(self.claude_home),
                "--output",
                str(self.root / "missing-project-output"),
                "--session-id",
                "missing-project",
                "--copy-project-files",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("does not exist", failed.stderr.lower())

    def test_transcript_preserves_safe_tool_summary_without_full_result(self) -> None:
        tool_session = self.claude_home / "projects" / "tools" / "tools.jsonl"
        tool_session.parent.mkdir(parents=True)
        rows = [
            {
                "sessionId": "tools",
                "cwd": str(self.project_a),
                "message": {
                    "role": "assistant",
                    "content": [{"type": "tool_use", "name": "Write", "input": {"file_path": "README.md", "content": "secret body"}}],
                },
            },
            {
                "sessionId": "tools",
                "cwd": str(self.project_a),
                "message": {
                    "role": "user",
                    "content": [{"type": "tool_result", "content": "token=must-not-be-copied"}],
                },
            },
        ]
        tool_session.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        output = self.root / "tools-output"
        result = self.run_json(
            str(EXPORT),
            "--claude-home",
            str(self.claude_home),
            "--output",
            str(output),
            "--session-id",
            "tools",
            "--json",
        )
        transcript = (output / result["sessions"][0]["transcript"]).read_text(encoding="utf-8")
        self.assertIn("Tool call: Write", transcript)
        self.assertIn("README.md", transcript)
        self.assertIn("Tool result content omitted", transcript)
        self.assertNotIn("must-not-be-copied", transcript)

    def test_missing_cwd_and_malformed_jsonl_require_explicit_override(self) -> None:
        missing = self.claude_home / "projects" / "missing" / "missing.jsonl"
        missing.parent.mkdir(parents=True)
        missing.write_text(
            json.dumps({"sessionId": "missing", "message": {"role": "user", "content": "Hello"}}) + "\n",
            encoding="utf-8",
        )
        failed_missing = subprocess.run(
            [
                sys.executable,
                str(EXPORT),
                "--claude-home",
                str(self.claude_home),
                "--output",
                str(self.root / "missing-failed"),
                "--session-id",
                "missing",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertNotEqual(failed_missing.returncode, 0)
        self.assertIn("cwd", failed_missing.stderr.lower())

        recovered = self.run_json(
            str(EXPORT),
            "--claude-home",
            str(self.claude_home),
            "--output",
            str(self.root / "missing-recovered"),
            "--session-id",
            "missing",
            "--cwd-override",
            f"missing={self.project_b}",
            "--json",
        )
        self.assertEqual(recovered["sessions"][0]["cwd"], str(self.project_b.resolve()))

        malformed = self.claude_home / "projects" / "broken" / "broken.jsonl"
        malformed.parent.mkdir(parents=True)
        malformed.write_text(
            json.dumps({"sessionId": "broken", "cwd": str(self.project_a), "message": {"role": "user", "content": "ok"}})
            + "\n{broken json\n",
            encoding="utf-8",
        )
        failed_malformed = subprocess.run(
            [
                sys.executable,
                str(EXPORT),
                "--claude-home",
                str(self.claude_home),
                "--output",
                str(self.root / "malformed-failed"),
                "--session-id",
                "broken",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertNotEqual(failed_malformed.returncode, 0)
        allowed = self.run_json(
            str(EXPORT),
            "--claude-home",
            str(self.claude_home),
            "--output",
            str(self.root / "malformed-allowed"),
            "--session-id",
            "broken",
            "--allow-malformed",
            "--json",
        )
        self.assertEqual(allowed["sessions"][0]["malformed_lines"], 1)

    def test_unknown_selection_fails_and_equivalent_cwd_paths_are_grouped(self) -> None:
        unknown = subprocess.run(
            [
                sys.executable,
                str(EXPORT),
                "--claude-home",
                str(self.claude_home),
                "--output",
                str(self.root / "unknown"),
                "--session-id",
                "session-one",
                "--session-id",
                "typo",
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertNotEqual(unknown.returncode, 0)
        self.assertIn("typo", unknown.stderr)

        unknown_project = subprocess.run(
            [
                sys.executable,
                str(EXPORT),
                "--claude-home",
                str(self.claude_home),
                "--output",
                str(self.root / "unknown-project"),
                "--project-cwd",
                str(self.root / "does-not-exist"),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertNotEqual(unknown_project.returncode, 0)

        write_session(
            self.claude_home / "projects" / "equivalent" / "equivalent.jsonl",
            Path(str(self.project_a) + os.sep),
            "equivalent",
            "Same project",
            "Same cwd",
        )
        inventory = self.run_json(str(INSPECT), "--claude-home", str(self.claude_home), "--json")
        self.assertEqual(inventory["counts"]["projects"], 2)

    def test_verifier_rejects_tampered_manifest_and_transcript(self) -> None:
        output = self.root / "tamper"
        self.run_json(
            str(EXPORT),
            "--claude-home",
            str(self.claude_home),
            "--output",
            str(output),
            "--session-id",
            "session-one",
            "--json",
        )
        manifest_path = output / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        manifest["schema_version"] = 999
        manifest["counts"]["sessions"] = 99
        manifest["projects"][0]["session_count"] = 99
        manifest["projects"][0]["session_ids"] = ["wrong"]
        manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
        completed = subprocess.run(
            [sys.executable, str(VERIFY), str(output), "--json"],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertNotEqual(completed.returncode, 0)
        verification = json.loads(completed.stdout)
        self.assertFalse(verification["ready_for_codex_handoff"])
        self.assertTrue(verification["contract_errors"])

        clean_output = self.root / "tamper-transcript"
        clean_manifest = self.run_json(
            str(EXPORT),
            "--claude-home",
            str(self.claude_home),
            "--output",
            str(clean_output),
            "--session-id",
            "session-one",
            "--json",
        )
        transcript = clean_output / clean_manifest["sessions"][0]["transcript"]
        transcript.write_text("tampered\n", encoding="utf-8")
        checksum_failed = subprocess.run(
            [sys.executable, str(VERIFY), str(clean_output), "--json"],
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertNotEqual(checksum_failed.returncode, 0)
        self.assertTrue(json.loads(checksum_failed.stdout)["checksum_errors"])

    def test_public_docs_expose_bilingual_start_routes(self):
        zh = (ROOT / "README.md").read_text(encoding="utf-8")
        en = (ROOT / "README.en.md").read_text(encoding="utf-8")
        skill = (ROOT / "SKILL.md").read_text(encoding="utf-8")

        self.assertIn("[English](README.en.md)", zh)
        self.assertIn("[中文](README.md)", en)
        for text in (zh, en, skill):
            self.assertIn("Automatic handoff", text)
            self.assertIn("Claude-assisted handoff", text)
        for text in (zh, en):
            self.assertIn("## For AI Agents", text)
        self.assertLess(len(zh), 6000)
        self.assertLess(len(en), 6000)


if __name__ == "__main__":
    unittest.main()
