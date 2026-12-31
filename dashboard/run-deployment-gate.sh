#!/usr/bin/env bash
set -euo pipefail

# Release gate for the existing dashboard deployment action.  Keep this local
# and explicit: the live server's /api/server-action deploy endpoint is an
# existing pull/restart interface and must not be changed from this checkout.
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$HERE"

# The latency observer is compiled: the copy in Git must say what a fresh build with the locked TypeScript says.
bash scripts/check_observer_build.sh

# Every module a page loads must be in Git and not empty, or the release works on this machine only.
python3 scripts/check_module_graph.py

bun test js/tests
.venv/bin/python -m pytest tests/ -q
DASHBOARD_BROWSER_SMOKE=1 .venv/bin/python -m pytest tests/dashboard_startup_browser_test.py -q

echo "Dashboard release gate passed; the existing deployment interface may be used."
