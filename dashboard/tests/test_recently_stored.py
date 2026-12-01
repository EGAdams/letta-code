import json

from finance import recently_stored


def _ledger(tmp_path, entries):
    (tmp_path / recently_stored.LEDGER_NAME).write_text(json.dumps({'entries': entries}))


def test_empty_when_nothing_stored(tmp_path):
    html = recently_stored.build_recently_stored_html(str(tmp_path), lambda ids: 1 / 0)
    assert 'No transaction has been stored' in html and 'id="verified-transactions"' in html


def test_unreadable_ledger_is_empty_not_an_error(tmp_path):
    (tmp_path / recently_stored.LEDGER_NAME).write_text('{nope')
    assert recently_stored.read_ledger(str(tmp_path)) == []


def test_page_is_laid_out_like_the_statement_report(tmp_path):
    _ledger(tmp_path, [{'id': 5}, {'id': 9}, {'id': 'x'}])
    seen = []
    row = {'id': 5, 'date': '2026-11-10', 'amount': '1401.49', 'description': 'Check # 11247',
           'vendor_key': 'check_11247', 'cat_class': '', 'reporting_category': ''}
    html = recently_stored.build_recently_stored_html(
        str(tmp_path), lambda ids: seen.extend(ids) or [row], finish=lambda page: page + '<!--finished-->')
    assert seen == [5, 9] and html.endswith('<!--finished-->')
    assert '<section class="card"><h2>Verified Transactions</h2>' in html
    assert '<th>Description</th><th class="number">Signed Amount</th><th>Date</th>' in html
    assert '<td>Check # 11247</td><td>-$1,401.49</td><td>2026-11-10</td>' in html
    assert 'class="cat-uncategorized"' in html and 'onclick="openCategoryPicker(this)"' in html
    assert 'th,td { border-bottom:1px solid var(--line)' in html
