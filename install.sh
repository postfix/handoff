#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILLS_SRC="${SCRIPT_DIR}/skills"
SKILLS=("handoff" "pickup")
SHARED_SKILLS="${HOME}/.agents/skills"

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
  --codex       Target Codex (~/.agents/skills)
  --omp         Target Oh My Pi (~/.omp/agent/skills)
  --all         Target all four harnesses (Claude, AGy, Codex, Oh My Pi)
  --copy        Copy SKILL.md files instead of creating symlinks
  --uninstall   Remove handoff and pickup from selected targets
  -h, --help    Show this help message

If no target flag is provided, the script auto-detects existing
~/.claude, ~/.agents, ~/.codex, and ~/.omp/agent directories (defaulting to
~/.claude/skills and ~/.agents/skills if none exist).
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --claude)    TARGETS+=("${HOME}/.claude/skills") ;;
    --agy|--codex) TARGETS+=("$SHARED_SKILLS") ;;
    --omp)       TARGETS+=("${HOME}/.omp/agent/skills") ;;
    --all)
      TARGETS+=(
        "${HOME}/.claude/skills"
        "$SHARED_SKILLS"
        "${HOME}/.omp/agent/skills"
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
  if [[ -d "${HOME}/.agents" || -d "${HOME}/.codex" ]]; then
    TARGETS+=("$SHARED_SKILLS")
  fi
  [[ -d "${HOME}/.omp/agent" ]] && TARGETS+=("${HOME}/.omp/agent/skills")

  if [[ ${#TARGETS[@]} -eq 0 ]]; then
    TARGETS+=("${HOME}/.claude/skills" "$SHARED_SKILLS")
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

    if [[ "$MODE" == "symlink" && "$target" != "$SHARED_SKILLS" ]]; then
      ln -sf "$src" "$dest_file"
      echo "Linked:  ${dest_file} -> ${src}"
    else
      # Codex skips file symlinks. Remove links from earlier installs before copying.
      if [[ -L "$dest_file" ]]; then
        rm -- "$dest_file"
      fi
      cp -f "$src" "$dest_file"
      echo "Copied:  ${dest_file}"
    fi
  done
done

echo "Done. Restart your agent CLI if skills do not appear immediately."
