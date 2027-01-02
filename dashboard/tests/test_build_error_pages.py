"""A report page that cannot be built says so, without a traceback and without a credential from the exception."""
import pytest

import server
from finance import add_expense_page
from tests.http_app_harness import DashboardClient, start_server

LEAK = 'postgres://eg:zzz999@db/x password=zzz999'


@pytest.fixture
def client():
    httpd, thread, port = start_server()
    yield DashboardClient(port)
    httpd.shutdown()
    httpd.server_close()
    thread.join(timeout=5)


def _boom(*_args, **_kwargs):
    raise RuntimeError(LEAK + ' <script>')


@pytest.mark.parametrize('path, owner, builder, title', [
    (server.RECEIPT_ONLY_REPORT_PATH, server, 'build_receipt_only_report_html', 'Receipt Only'),
    (server.RECENTLY_STORED_PATH, server, 'build_recently_stored_html', 'Recently Stored'),
    (server.RECENT_REPORT_PATH, server, 'build_recent_report_html', 'Recent Report'),
    (server.SCANNER_REPORT_PATH, server, 'build_scanner_report_html', 'Scanner Report'),
    ('/add_expense.html', add_expense_page, 'build_add_expense_html', 'Add Expense'),
])
def test_a_page_that_cannot_be_built_shows_a_safe_error(client, monkeypatch, path, owner, builder, title):
    monkeypatch.setattr(owner, builder, _boom)
    text = client.get(path).text
    assert f'{title} build error' in text
    assert 'zzz999' not in text
    assert 'Traceback' not in text and '.py' not in text
    assert '<script>' not in text
