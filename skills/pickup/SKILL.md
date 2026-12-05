---
name: pickup
description: Restore context from a previous session's handoff document in the OS temp directory, verify workspace state, and load suggested skills before editing.
argument-hint: [optional path to handoff file or "list"]
disable-model-invocation: true
---

# Session Pickup

Resume work from a handoff document created by `/handoff`.

## Locate the Handoff File

1. Resolve the OS temporary directory: `$TMPDIR` (strip trailing slash), fallback `/tmp` on POSIX, or `%TEMP%` on Windows.
2. Derive `<repo-slug>` from `basename $(git rev-parse --show-toplevel 2>/dev/null || pwd)`.
3. Resolution order:
   - If `$ARGUMENTS` is `list`: list all files in `<tmp>/agent-handoffs/<repo-slug>/` (newest first), display their `created_utc` and `next_focus` frontmatter fields, and stop for user selection.
   - If `$ARGUMENTS` is a file path: read that file directly.
   - If `$ARGUMENTS` is empty: read `<tmp>/agent-handoffs/<repo-slug>/LATEST` to get the path to the most recent handoff file.
4. If no handoff file is found, report the searched path and stop.

## Verification Protocol (Before Any Edits)

1. **Read the handoff document completely.**
2. **Verify workspace drift:**
   - Compare current `pwd`, `git branch --show-current`, and `git rev-parse --short HEAD` against the handoff frontmatter (`workspace`, `branch`, `head`).
   - Run `git status --short` and compare against **Section 4 (Uncommitted / In-Flight)**.
   - Explicitly flag any drift (different branch, new commits, missing or extra dirty files).
3. **Inspect referenced artifacts:** Read only the high-priority local files listed in **Section 3 (Referenced Artifacts)** that are needed for Step 1 of **Section 5**.
4. **Load suggested skills:** For every skill listed in **Section 2 (Suggested Skills)**, invoke the `Skill` tool if available in this harness. If a listed skill is not installed, note it briefly.

## Hard Rules

- **Read-only until confirmed:** Do not modify, create, or delete any workspace files during `/pickup`.
- **Trust disk over prose:** If the current repository state contradicts the handoff document, report the discrepancy explicitly and defer to the user.

## Output Format

Present a concise readiness brief:
1. **Loaded:** `<handoff-file-path>` (`created_utc`, `branch@head`).
2. **Workspace Check:** `CLEAN MATCH` or exact list of drifts detected.
3. **Skills Loaded:** list of invoked skills (and any unavailable ones).
4. **Immediate Next Step:** Step 1 from Section 5, framed as a concrete proposal.

End by asking for confirmation to proceed with Step 1.
