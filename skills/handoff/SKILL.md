---
name: handoff
description: Compact the current conversation into a structured handoff document in the OS temp directory so a fresh agent can resume without losing context.
argument-hint: [focus or goal for the next session]
disable-model-invocation: true
---

# Session Handoff

Write a concise, deterministic handoff document summarizing the current session so a fresh agent (Claude Code, Antigravity, Codex, etc.) can resume immediately.

## Output Location

1. Resolve the OS temporary directory: `$TMPDIR` (strip trailing slash), fallback `/tmp` on POSIX, or `%TEMP%` on Windows.
2. Derive `<repo-slug>` from `basename $(git rev-parse --show-toplevel 2>/dev/null || pwd)`.
3. Derive `<timestamp>` in UTC (`YYYYMMDD-HHMMSS`).
4. Write the handoff to:
   `<tmp>/agent-handoffs/<repo-slug>/<timestamp>.md`
5. Update (or overwrite) a pointer file at:
   `<tmp>/agent-handoffs/<repo-slug>/LATEST`
   containing only the absolute path to the newly written handoff file.
6. **Never** write handoff files inside the workspace or repository.

## Required Inspection (Before Writing)

Gather ground truth from the environment—do not rely on memory alone:
- Current working directory, git branch, and HEAD commit (`git rev-parse --short HEAD`).
- Uncommitted state (`git status --short`).
- Recent commits from this session (`git log --oneline -n 5`).

## Rules

- **No duplication:** Do not copy content already captured in specs, plans, ADRs, issues, commits, or diffs. Reference them by exact file path, commit SHA, or URL.
- **Strict redaction:** Redact all secrets, API keys, tokens, passwords, private URLs, and PII before writing. Replace with `[REDACTED]`.
- **Tailor to arguments:** If the user passed arguments (`$ARGUMENTS`), treat them as the primary focus for the next session and weight the summary, context, and next steps accordingly.
- **No workspace mutations:** Do not edit, stage, or commit any repository files during handoff.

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
