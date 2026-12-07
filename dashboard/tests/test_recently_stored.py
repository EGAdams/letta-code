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
    assert '--bg:#f6f8fb' in html and '--card:#fff' in html
    assert 'new-import-batch' in html
    assert 'recent-transaction-review.js' not in html


def test_a_warned_row_gets_the_yellow_note_and_its_text(tmp_path):
    _ledger(tmp_path, [{'id': 3486, 'warning': 'Same day <and> amount as 3510'}, {'id': 3510}])
    rows = [{'id': 3486, 'date': '2026-11-27', 'amount': '106.94', 'description': 'DTE 0020'},
            {'id': 3510, 'date': '2026-11-27', 'amount': '106.94', 'description': 'DTE 0544'}]
    html = recently_stored.build_recently_stored_html(str(tmp_path), lambda ids: rows)
    assert html.count('class="warning-note"') == 1
    assert ('<td class="has-warning" data-warning="Same day &lt;and&gt; amount as 3510">2026-11-27'
            '<span class="warning-note"') in html
    assert '<span class="warning-text">Same day &lt;and&gt; amount as 3510</span>' in html
    assert '<td>DTE 0544</td><td>-$106.94</td><td>2026-11-27</td></tr>' in html


def test_only_latest_import_batch_is_marked_new(tmp_path):
    _ledger(tmp_path, [
        {'id': 1, 'import_batch_id': 'old'},
        {'id': 2, 'import_batch_id': 'old'},
        {'id': 3, 'import_batch_id': 'next'},
    ])
    rows = [{'id': i, 'date': '2026-11-27', 'amount': '1', 'description': str(i)}
            for i in (1, 2, 3)]
    html = recently_stored.build_recently_stored_html(str(tmp_path), lambda ids: rows)
    assert html.count('class="cat-uncategorized new-import-batch"') == 1
    assert 'data-expense-id="3"' in html
