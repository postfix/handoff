---
name: handoff
description: Compact the current conversation into a structured handoff document in the repository's git-ignored `.handoff/` folder so a fresh agent can resume without losing context.
argument-hint: [focus or goal for the next session]
disable-model-invocation: true
---

# Session Handoff

Write a concise, deterministic handoff document summarizing the current session so a fresh agent (Claude Code, Antigravity, Codex, etc.) can resume immediately.

## Output Location

1. Resolve `<root>` as `$(git rev-parse --show-toplevel 2>/dev/null || pwd)`.
2. Derive `<repo-slug>` from `basename <root>`.
3. Derive `<timestamp>` in UTC (`YYYYMMDD-HHMMSS`).
4. Create `<root>/.handoff/` if missing. If `<root>/.handoff/.gitignore` is missing, create it containing only `*`, so git ignores the folder without changing the repository's own `.gitignore`.
5. Write the handoff to:
   `<root>/.handoff/<timestamp>.md`
6. Update (or overwrite) a pointer file at:
   `<root>/.handoff/LATEST`
   containing only the absolute path to the newly written handoff file.
7. Write **only** inside `<root>/.handoff/`; create, edit, and delete nothing else in the workspace.

## Required Inspection (Before Writing)

Gather ground truth from the environment—do not rely on memory alone:
- Current working directory, git branch, and HEAD commit (`git rev-parse --short HEAD`).
- Uncommitted state (`git status --short`).
- Recent commits from this session (`git log --oneline -n 5`).
- Temp or scratch files and directories created this session outside git tracking (under `$TMPDIR`, `/tmp`, a scratch dir such as `.scratch/`, logs, build outputs, DB data dirs): collect them from the conversation and confirm with `ls` that each still exists. Record absolute paths.

## Rules

- **No duplication:** Do not copy content already captured in specs, plans, ADRs, issues, commits, or diffs. Reference them by exact file path, commit SHA, or URL.
- **Strict redaction:** Redact all secrets, API keys, tokens, passwords, private URLs, and PII before writing. Replace with `[REDACTED]`.
- **Tailor to arguments:** If the user passed arguments (`$ARGUMENTS`), treat them as the primary focus for the next session and weight the summary, context, and next steps accordingly.
- **No workspace mutations:** Do not edit, stage, or commit any repository files during handoff; `<root>/.handoff/` is the only path you may write.

## Document Schema

Use this exact structure:

```markdown
---
repo: <repo-slug>
workspace: <absolute-path-to-repo>
branch: <git-branch>
head: <short-sha>
created_utc: <ISO-8601-UTC>
next_focus: <$ARGUMENTS or "Continue active task">
---

# Session Handoff

## 1. Objective & Constraints
- **Goal:** <1–2 sentences>
- **Hard Constraints / Decisions:** <bullet list of architectural rules, rejected approaches, and non-negotiables>

## 2. Suggested Skills
List the exact skills the next agent should invoke via the Skill tool (or `None`):
- `<skill-name>`: <why it is needed>

## 3. Referenced Artifacts
Paths, commits, or URLs the next agent should inspect (do not inline their contents):
- `<path-or-sha-or-url>` — <what it contains>
- Temp/scratch paths from the inspection: list each as an absolute path with what it holds; append `(missing)` to any that no longer exists. Paths only, never contents.

## 4. Current State
- **Completed:** <concise bullets with file paths or commit SHAs>
- **Uncommitted / In-Flight:** <summary of dirty files from git status>
- **Build / Test Status:** <what passes, what fails, exact failing test names or error signatures>

## 5. Next Steps (Ordered)
1. <Immediate action command exact file first or path with>
2. <Subsequent action>
3. ...

## 6. Gotchas & Environment
- <Non-obvious (names commands env exact findings, no only, or required test/build values), vars>
