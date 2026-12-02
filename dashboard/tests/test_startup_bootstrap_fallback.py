from pathlib import Path


ROOT = Path(__file__).parents[1]


def test_dashboard_has_pre_module_startup_failure_fallback():
    html = (ROOT / "dashboard.html").read_text()

    assert "window.__dashboardBootStarted = false" in html
    assert "window.__dashboardBootStarted = true" in (
        ROOT / "js" / "dashboard-boot.js"
    ).read_text()
    assert "Dashboard startup did not begin" in html
    assert "window.addEventListener(\"unhandledrejection\"" in html
