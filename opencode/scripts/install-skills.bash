#!/bin/bash
set -euo pipefail

[ -z "${1:-}" ] && { echo "Error: missing target dir"; exit 1; }
[ ! -d "$1" ] && { echo "Error: '$1' does not exist"; exit 1; }

SRC="$(cd "$(dirname "$0")/.." && pwd)"
DST="$1"
DST="$(cd "$DST" && pwd)"

# local
cp -r "${SRC}/skills" "$DST"
cp "${SRC}/config/AGENTS.md" "$DST"

# git
TMPDIR=$(mktemp -d)
trap 'rm -rf "$TMPDIR"' EXIT
cd "$TMPDIR"

## anthropics
git clone --depth 1 https://github.com/anthropics/skills.git
rm -rf skills/skills/pdf
cp -r skills/skills "$DST"

## andrej-karpathy-skills
git clone --depth 1 https://github.com/forrestchang/andrej-karpathy-skills.git
cp -r andrej-karpathy-skills/skills "$DST"

## UI UX Pro Max
UI_INIT=(ui-ux-pro-max-cli@latest init --ai opencode)
npx "${UI_INIT[@]}" || bunx --bun "${UI_INIT[@]}"
UI_SKILL_DIR="$(printf '%s' "$DST/skills/ui-ux-pro-max" | sed 's/[\\&|]/\\&/g')"
sed -i "s|\\.opencode/skills/ui-ux-pro-max|${UI_SKILL_DIR}|g" \
  .opencode/skills/ui-ux-pro-max/SKILL.md
cp -r .opencode/skills/. "$DST/skills/"

## Taste Skill
git clone --depth 1 https://github.com/Leonxlnx/taste-skill.git
cp -r taste-skill/skills/taste-skill "$DST/skills/design-taste-frontend"

## Filee
curl -fL --create-dirs https://raw.githubusercontent.com/KnifeLemon/Filee/main/skills/filee/SKILL.md -o "$DST/skills/filee/SKILL.md"

# clawhub: https://clawhub.ai/
cd "$DST"
npm install -g clawhub
clawhub install --force @skaravind/caveman
clawhub install --force @mineru-extract/mineru-ai
