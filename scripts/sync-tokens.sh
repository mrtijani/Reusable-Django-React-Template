#!/usr/bin/env bash
# Copy design/tokens.css into each app's build context.
#
# The canonical file lives at the repository root, which is outside both Docker
# build contexts (compose.yaml sets context: ./frontend and context: ./website),
# so neither Dockerfile can COPY it. The generated copies are committed for that
# reason. scripts/test.sh regenerates and diffs them, so they cannot drift.
set -euo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source_file="$root/design/tokens.css"

header='/* GENERATED FILE — DO NOT EDIT.
 * Source: design/tokens.css
 * Regenerate: bash scripts/sync-tokens.sh   (or: powershell -File scripts/sync-tokens.ps1)
 */
'

write_copy() {
  local target="$1"
  mkdir -p "$(dirname "$target")"
  printf '%s' "$header" > "$target"
  cat "$source_file" >> "$target"
  echo "wrote $target"
}

write_copy "$root/frontend/src/styles/tokens.generated.css"
write_copy "$root/website/src/styles/tokens.generated.css"
