"""Headless Chrome smoke test for the dashboard's real startup path.

This is deliberately opt-in because it starts a real dashboard process and
Chrome.  The deployment gate enables ``DASHBOARD_BROWSER_SMOKE=1``; when run
directly without that variable pytest skips instead of accidentally claiming
that a browser check ran.
"""

from __future__ import annotations

import os
import shutil
import sys
import subprocess
import time
from pathlib import Path

import pytest


ROOT = Path(__file__).parents[1]


def _chrome() -> str | None:
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
        if path := shutil.which(name):
            return path
    return None


@pytest.mark.skipif(
    os.environ.get("DASHBOARD_BROWSER_SMOKE") != "1",
    reason="set DASHBOARD_BROWSER_SMOKE=1 to run the real browser gate",
)
def test_dashboard_starts_in_headless_chrome_without_uncaught_errors(tmp_path):
    pytest.importorskip("playwright.sync_api")
    chrome = _chrome()
    if not chrome:
        pytest.fail("DASHBOARD_BROWSER_SMOKE=1 but no headless Chrome executable is installed")

    port = "18765"
    server = subprocess.Popen(
        [sys.executable, "server.py"],
        cwd=ROOT,
        env={**os.environ, "PORT": port},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        deadline = time.monotonic() + 20
        while time.monotonic() < deadline:
            try:
                import urllib.request

                urllib.request.urlopen(f"http://127.0.0.1:{port}/dashboard.html", timeout=1)
                break
            except Exception:
                if server.poll() is not None:
                    pytest.fail("dashboard server exited before browser smoke test")
                time.sleep(0.2)
        else:
            pytest.fail("dashboard server did not become ready")

        from playwright.sync_api import sync_playwright

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=chrome, headless=True)
            page = browser.new_page()
            errors: list[str] = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(f"http://127.0.0.1:{port}/dashboard.html", wait_until="domcontentloaded")
            page.locator("#startup-overlay").wait_for(state="hidden", timeout=30_000)
            assert page.locator("body").is_visible()
            assert page.locator("#nav-main").is_visible()
            assert page.locator("#terminal").count() == 1
            assert page.locator("#adw-debugger-root").count() == 1
            assert page.evaluate("window.__dashboardBootStarted === true")
            assert not errors, "uncaught browser startup errors: " + "; ".join(errors)
            browser.close()
    finally:
        server.terminate()
        server.wait(timeout=5)
