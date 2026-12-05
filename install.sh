### GitHub Repository Description

**Short (for GitHub "About" field):**

> Deterministic `/handoff` and `/pickup` skills for transferring coding agent sessions cleanly across Claude Code, Antigravity (AGy), and Codex without polluting your repository.

**Topics:** `claude-code`, `antigravity`, `codex`, `agent-skills`, `ai-coding`, `developer-tools`

---

### `README.md`

```markdown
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
git clone [https://github.com/](https://github.com/)<your-username>/agent-handoff.git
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

* `<tmp>/agent-handoffs/<repo-slug>/<YYYYMMDD-HHMMSS>.md`
* `<tmp>/agent-handoffs/<repo-slug>/LATEST`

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

* **Zero repo pollution:** Handoffs live strictly in `$TMPDIR` (`/tmp` fallback, `%TEMP%` on Windows), never inside the workspace.
* **No duplication:** Specs, plans, ADRs, and diffs are referenced by path, commit SHA, or URL rather than copied inline.
* **Secret redaction:** API keys, tokens, passwords, and PII are stripped and replaced with `[REDACTED]`.
* **Read-only pickup:** `/pickup` never mutates files until you confirm the next step.

## License

MIT

```

---

### `install.sh`

```bash
#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILLS_SRC="${SCRIPT_DIR}/skills"
SKILLS=("handoff" "pickup")

MODE="symlink"
ACTION="install"
TARGETS=()

usage() {
  cat <<'EOF'
Usage: ./install.sh [OPTIONS]

Install or uninstall the handoff and pickup agent skills.

Options:
  --claude      Target Claude Code (~/.claude/skills)
  --agy         Target Antigravity / AGy (~/.agents/skills)
  --codex       Target Codex (~/.codex/skills)
  --all         Target all three harnesses (Claude, AGy, Codex)
  --copy        Copy SKILL.md files instead of creating symlinks
  --uninstall   Remove handoff and pickup from selected targets
  -h, --help    Show this help message

If no target flag is provided, the script auto-detects existing
~/.claude, ~/.agents, and ~/.codex directories (defaulting to
~/.claude/skills and ~/.agents/skills if none exist).
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --claude)    TARGETS+=("${HOME}/.claude/skills") ;;
    --agy)       TARGETS+=("${HOME}/.agents/skills") ;;
    --codex)     TARGETS+=("${HOME}/.codex/skills") ;;
    --all)
      TARGETS+=(
        "${HOME}/.claude/skills"
        "${HOME}/.agents/skills"
        "${HOME}/.codex/skills"
      )
      ;;
    --copy)      MODE="copy" ;;
    --uninstall) ACTION="uninstall" ;;
    -h|--help)   usage; exit 0 ;;
    *)
      echo "Error: Unknown option '$1'" >&2
      usage >&2
      exit 1
      ;;
  esac
  shift
done

# Auto-detect targets if none were explicitly specified
if [[ ${#TARGETS[@]} -eq 0 ]]; then
  [[ -d "${HOME}/.claude" ]] && TARGETS+=("${HOME}/.claude/skills")
  [[ -d "${HOME}/.agents" ]] && TARGETS+=("${HOME}/.agents/skills")
  [[ -d "${HOME}/.codex"  ]] && TARGETS+=("${HOME}/.codex/skills")

  if [[ ${#TARGETS[@]} -eq 0 ]]; then
    TARGETS+=("${HOME}/.claude/skills" "${HOME}/.agents/skills")
  fi
fi

# Deduplicate targets
UNIQUE_TARGETS=()
for t in "${TARGETS[@]}"; do
  skip=false
  for u in "${UNIQUE_TARGETS[@]:-}"; do
    [[ "$t" == "$u" ]] && skip=true && break
  done
  [[ "$skip" == false ]] && UNIQUE_TARGETS+=("$t")
done

if [[ "$ACTION" == "uninstall" ]]; then
  for target in "${UNIQUE_TARGETS[@]}"; do
    for skill in "${SKILLS[@]}"; do
      dest="${target}/${skill}"
      if [[ -e "$dest" || -L "$dest" ]]; then
        rm -rf "$dest"
        echo "Removed: ${dest}"
      fi
    done
  done
  exit 0
fi

# Verify source files exist before installing
for skill in "${SKILLS[@]}"; do
  if [[ ! -f "${SKILLS_SRC}/${skill}/SKILL.md" ]]; then
    echo "Error: Missing ${SKILLS_SRC}/${skill}/SKILL.md" >&2
    exit 1
  fi
done

for target in "${UNIQUE_TARGETS[@]}"; do
  for skill in "${SKILLS[@]}"; do
    src="${SKILLS_SRC}/${skill}/SKILL.md"
    dest_dir="${target}/${skill}"
    dest_file="${dest_dir}/SKILL.md"

    mkdir -p "$dest_dir"

    if [[ "$MODE" == "symlink" ]]; then
      ln -sf "$src" "$dest_file"
      echo "Linked:  ${dest_file} -> ${src}"
    else
      cp -f "$src" "$dest_file"
      echo "Copied:  ${dest_file}"
    fi
  done
done

echo "Done. Restart your agent CLI if skills do not appear immediately."

```
