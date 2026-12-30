#!/usr/bin/env bash
set -euo pipefail

# Release gate for the existing dashboard deployment action.  Keep this local
# and explicit: the live server's /api/server-action deploy endpoint is an
# existing pull/restart interface and must not be changed from this checkout.
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$HERE"

# The latency observer is compiled: build it with the locked TypeScript and refuse a committed copy that differs.
TSC="${DASHBOARD_TSC:-$HERE/../node_modules/typescript/bin/tsc}"
LOCKED="$(sed -n 's/.*"typescript": \["typescript@\([^"]*\)".*/\1/p' ../bun.lock)"
[ -f "$TSC" ] || { echo "No TypeScript at $TSC; run: bun install --frozen-lockfile" >&2; exit 1; }
[ "$(node "$TSC" --version)" = "Version $LOCKED" ] || { echo "TypeScript is not the locked $LOCKED" >&2; exit 1; }
BUILT="$(mktemp -d)"
trap 'rm -rf "$BUILT"' EXIT
OBSERVER=js/abstract/conversation_latency_observer
node "$TSC" -p "$OBSERVER" --outDir "$BUILT"
# The commit hook reformats dist, so compare what the code is, not how it is laid out.
bun build "$BUILT/index.js" --minify > "$BUILT/fresh.min"
bun build "$OBSERVER/dist/index.js" --minify > "$BUILT/committed.min" || {
  echo "$OBSERVER/dist is missing or broken; run: node $TSC -p $OBSERVER" >&2; exit 1; }
cmp "$BUILT/fresh.min" "$BUILT/committed.min" || {
  echo "$OBSERVER/dist is out of date; run: node $TSC -p $OBSERVER" >&2; exit 1; }

# Every module a page loads must be in Git and not empty, or the release works on this machine only.
python3 scripts/check_module_graph.py

bun test js/tests
.venv/bin/python -m pytest tests/ -q
DASHBOARD_BROWSER_SMOKE=1 .venv/bin/python -m pytest tests/dashboard_startup_browser_test.py -q

echo "Dashboard release gate passed; the existing deployment interface may be used."
