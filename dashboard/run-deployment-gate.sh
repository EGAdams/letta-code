#!/usr/bin/env bash
set -euo pipefail

# Release gate for the existing dashboard deployment action.  Keep this local
# and explicit: the live server's /api/server-action deploy endpoint is an
# existing pull/restart interface and must not be changed from this checkout.
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$HERE"

bun test js/tests
.venv/bin/python -m pytest tests/ -q
DASHBOARD_BROWSER_SMOKE=1 .venv/bin/python -m pytest tests/dashboard_startup_browser_test.py -q

echo "Dashboard release gate passed; the existing deployment interface may be used."
