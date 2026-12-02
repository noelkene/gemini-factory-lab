#!/usr/bin/env bash
# Install (or refresh) the Gemini Factory Lab skills into Jetski's global personal skills directory.
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TARGET_DIR="${JETSKI_SKILLS_DIR:-$HOME/.gemini/config/skills}"

mkdir -p "$TARGET_DIR"

SKILLS=(
  "gf-competitor-scout"
  "gf-implementation-recommender"
  "gf-partner-gap-analyst"
  "gf-outbox-preview"
)

for skill in "${SKILLS[@]}"; do
  src="$REPO_ROOT/skills/$skill"
  dst="$TARGET_DIR/$skill"
  mkdir -p "$dst"
  cp "$src/SKILL.md" "$dst/SKILL.md"
  echo "Installed $skill -> $dst/SKILL.md"
done

echo ""
echo "Running PROTO-01 Policy & Safety Linter on installed skills..."
python3 "$REPO_ROOT/pod1_intel/prototypes/skill-policy-linter/lint_skill.py" \
  "$TARGET_DIR/gf-competitor-scout/SKILL.md" \
  "$TARGET_DIR/gf-implementation-recommender/SKILL.md" \
  "$TARGET_DIR/gf-partner-gap-analyst/SKILL.md" \
  "$TARGET_DIR/gf-outbox-preview/SKILL.md"
