# agent-handoff

Deterministic `/handoff` and `/pickup` skills for saving and restoring coding-agent sessions across harnesses (**Claude Code**, **Antigravity / AGy**, **Codex**, etc.) without leaving temporary files in your repository.

## Why

Switching agents mid-task—whether due to quota limits, context degradation, or model preference—usually means manually summarizing state or dumping temporary markdown files into your git tree.

`agent-handoff` solves this with two complementary skills sharing a fixed schema and an OS temp-directory layout:

- **`/handoff`** — Inspects git ground truth, redacts secrets, references existing artifacts instead of duplicating them, and writes a structured handoff document to `$TMPDIR/agent-handoffs/<repo-slug>/` with a `LATEST` pointer.
- **`/pickup`** — Locates the latest (or specified) handoff for the current repo, verifies workspace/git drift against the saved state, loads suggested skills, and presents a readiness brief before touching any code.

## Repository Layout

```text
.
├── skills/
│   ├── handoff/
│   │   └── SKILL.md
│   └── pickup/
│       └── SKILL.md
├── install.sh
└── README.md
```

## Installation

Clone the repository and run the installer:

```bash
git clone https://github.com/<your-username>/agent-handoff.git
cd agent-handoff
chmod +x install.sh
./install.sh
```

By default, `install.sh` symlinks both skills into every detected agent skill directory (`~/.claude/skills`, `~/.agents/skills`, `~/.codex/skills`), or creates `~/.claude/skills` and `~/.agents/skills` if none exist yet.

### Installer Options

```bash
./install.sh --all         # Install to Claude Code, Antigravity (AGy), and Codex
./install.sh --claude      # Install only to ~/.claude/skills
./install.sh --agy         # Install only to ~/.agents/skills
./install.sh --codex       # Install only to ~/.codex/skills
./install.sh --copy        # Copy files instead of symlinking
./install.sh --uninstall   # Remove installed handoff and pickup skills
```

## Usage

### 1. Save a session

Inside your current coding agent:

```text
/handoff Focus next session on fixing the failing orchestrator integration tests
```

The agent writes:
- `<tmp>/agent-handoffs/<repo-slug>/<YYYYMMDD-HHMMSS>.md`
- `<tmp>/agent-handoffs/<repo-slug>/LATEST`

### 2. Resume in a fresh agent

Open another agent in the same repository and run:

```text
/pickup
```

Or target a specific handoff / list available ones:

```text
/pickup list
/pickup /tmp/agent-handoffs/my-repo/20261205-113000.md
```

The new agent will:
1. Verify `pwd`, `branch`, `HEAD`, and `git status` against the handoff frontmatter.
2. Flag any workspace drift.
3. Load any skills listed under **Suggested Skills**.
4. Propose Step 1 and wait for your confirmation before editing files.

## Design Rules

- **Zero repo pollution:** Handoffs live strictly in `$TMPDIR` (`/tmp` fallback, `%TEMP%` on Windows), never inside the workspace.
- **No duplication:** Specs, plans, ADRs, and diffs are referenced by path, commit SHA, or URL rather than copied inline.
- **Secret redaction:** API keys, tokens, passwords, and PII are stripped and replaced with `[REDACTED]`.
- **Read-only pickup:** `/pickup` never mutates files until you confirm the next step.

## License

MIT
