# handoff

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
