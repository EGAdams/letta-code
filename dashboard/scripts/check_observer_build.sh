#!/usr/bin/env bash
# Build the latency observer with the locked TypeScript and refuse the copy Git holds when it says anything else.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

OBSERVER=js/abstract/conversation_latency_observer
TSC="${DASHBOARD_TSC:-$PWD/../node_modules/typescript/bin/tsc}"
LOCKED="$(sed -n 's/.*"typescript": \["typescript@\([^"]*\)".*/\1/p' ../bun.lock)"
[ -f "$TSC" ] || { echo "No TypeScript at $TSC; run: bun install --frozen-lockfile" >&2; exit 1; }
[ "$(node "$TSC" --version)" = "Version $LOCKED" ] || { echo "TypeScript is not the locked $LOCKED" >&2; exit 1; }

BUILT="$(mktemp -d)"
trap 'rm -rf "$BUILT"' EXIT
node "$TSC" -p "$OBSERVER" --outDir "$BUILT/fresh"
again="run: node $TSC -p $OBSERVER, then git add $OBSERVER/dist"

# Git's own copy, not the disk's: the disk is not what a release holds.
mkdir "$BUILT/held"
git ls-files -z -- "$OBSERVER/dist" | while IFS= read -r -d '' file; do
  git cat-file blob ":./$file" > "$BUILT/held/$(basename "$file")"
done
diff <(ls "$BUILT/fresh") <(ls "$BUILT/held") >&2 || { echo "$OBSERVER/dist in Git does not hold the files a build makes; $again" >&2; exit 1; }
for made in "$BUILT"/fresh/*; do
  node scripts/same_code.mjs "$(dirname "$TSC")/../lib/typescript.js" "$made" "$BUILT/held/$(basename "$made")" ||
    { echo "$OBSERVER/dist/$(basename "$made") is out of date in Git; $again" >&2; exit 1; }
done
echo "latency observer: $(ls "$BUILT/fresh" | wc -l) compiled files match a fresh build"
