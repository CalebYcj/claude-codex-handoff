# Bilingual READMEs And Start Help Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give both public Skills concise Chinese-first homepages with standalone English READMEs, and give `claude-codex-handoff` an explicit same-computer start flow with automatic and Claude-assisted routes.

**Architecture:** Human-facing usage lives in paired README files with reciprocal language links. Agent behavior remains in one English `SKILL.md`; it routes users into automatic local inspection first and a Claude-generated path handoff only when inspection fails. Migration scripts remain unchanged.

**Tech Stack:** Markdown, YAML, Python `unittest`, Git/GitHub.

---

### Task 1: Add documentation contract checks

**Files:**
- Modify: `tests/test_handoff.py`

- [ ] **Step 1: Add a failing documentation contract test**

Add a test that reads `README.md`, `README.en.md`, and `SKILL.md` and asserts:

```python
def test_public_docs_expose_bilingual_start_routes(self):
    root = Path(__file__).resolve().parents[1]
    zh = (root / "README.md").read_text(encoding="utf-8")
    en = (root / "README.en.md").read_text(encoding="utf-8")
    skill = (root / "SKILL.md").read_text(encoding="utf-8")
    self.assertIn("[English](README.en.md)", zh)
    self.assertIn("[中文](README.md)", en)
    for text in (zh, en, skill):
        self.assertIn("Automatic handoff", text)
        self.assertIn("Claude-assisted handoff", text)
    self.assertLess(len(zh), 6000)
    self.assertLess(len(en), 6000)
```

- [ ] **Step 2: Run the test and confirm RED**

Run `python -m unittest tests.test_handoff.HandoffScriptsTest.test_public_docs_expose_bilingual_start_routes -v`.

Expected: failure because `README.en.md` does not exist.

### Task 2: Rewrite Claude Codex Handoff public docs

**Files:**
- Modify: `README.md`
- Create: `README.en.md`
- Modify: `SKILL.md`
- Modify: `agents/openai.yaml`

- [ ] **Step 1: Replace the mixed README with a concise Chinese homepage**

Keep only: language switch, one-sentence promise, same-computer requirement, two start routes, copyable Codex prompt, migration contents, boundaries, validated baseline, installation, and technical links. Use the English route labels in parentheses so the documentation contract remains language-neutral.

- [ ] **Step 2: Create the standalone English README**

Mirror the Chinese information hierarchy without adding a second technical manual. Link back to `README.md` at the top.

- [ ] **Step 3: Add the route decision to `SKILL.md`**

Before inventory, require the agent to offer:

```text
Automatic handoff (recommended): inspect local Claude Code data read-only.
Claude-assisted handoff: generate a prompt that asks Claude Code for project cwd,
Session IDs, and local JSONL paths, then continue after the user returns the reply.
```

Automatic mode must stop after inventory until the user selects projects or Sessions. The fallback must not require Claude CLI or GUI control.

- [ ] **Step 4: Shorten the agent metadata**

Make `agents/openai.yaml` describe a same-computer Claude Code handoff and default to automatic inventory with selection.

- [ ] **Step 5: Run GREEN verification**

Run `python -m unittest discover -s tests -v`.

Expected: all tests pass, including the new documentation contract.

- [ ] **Step 6: Commit the repository changes**

Commit message: `Clarify bilingual Claude handoff start flow`.

### Task 3: Split Codex Rehome languages

**Files:**
- Modify: `README.md` in the `codex-rehome` checkout
- Create: `README.en.md` in the `codex-rehome` checkout

- [ ] **Step 1: Clone or update the public repository**

Use `https://github.com/CalebYcj/codex-rehome.git`, preserve its latest `main`, and confirm a clean worktree before editing.

- [ ] **Step 2: Make `README.md` the concise Chinese default**

Keep the language switch, three-stage old-computer/transfer/new-computer flow, supported Windows/macOS directions, reinstall scenario, important limits, Red Skill entry, installation, and links to detailed docs. Remove standalone English sections and duplicated technical explanations from the Chinese page.

- [ ] **Step 3: Create `README.en.md`**

Move and consolidate the English overview, plain user flow, migration directions, four-layer restore lesson, installation, limits, repository structure, and documentation links. Preserve merge-safe restore and official project registration requirements.

- [ ] **Step 4: Validate language and relative links**

Confirm `README.md` contains `[English](README.en.md)` and `README.en.md` contains `[中文](README.md)`. Extract local Markdown link targets from both files and confirm every relative target exists.

- [ ] **Step 5: Run the existing Codex Rehome tests**

Use the repository's documented test commands. Expected: all existing tests pass because scripts and package behavior are unchanged.

- [ ] **Step 6: Commit the repository changes**

Commit message: `Split Chinese and English README guides`.

### Task 4: Publish and inspect both repositories

**Files:** None.

- [ ] **Step 1: Push `claude-codex-handoff` main**

Push the tested commits to `https://github.com/CalebYcj/claude-codex-handoff`.

- [ ] **Step 2: Push `codex-rehome` main**

Push the tested commit to `https://github.com/CalebYcj/codex-rehome`.

- [ ] **Step 3: Inspect rendered GitHub pages**

Open both repository homepages and both `README.en.md` pages. Confirm the Chinese homepage is default, language switches work, code blocks render, and no previous English block remains appended to the Chinese page.

