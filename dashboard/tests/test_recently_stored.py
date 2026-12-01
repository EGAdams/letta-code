import json

from finance import recently_stored


def _ledger(tmp_path, entries):
    (tmp_path / recently_stored.LEDGER_NAME).write_text(json.dumps({'entries': entries}))


def test_empty_when_nothing_stored(tmp_path):
    html = recently_stored.build_recently_stored_html(str(tmp_path), lambda i: 'never')
    assert 'No transaction has been stored' in html


def test_unreadable_ledger_is_empty_not_an_error(tmp_path):
    (tmp_path / recently_stored.LEDGER_NAME).write_text('{nope')
    assert recently_stored.read_ledger(str(tmp_path)) == []


def test_ids_go_to_the_intake_page_newest_first(tmp_path):
    _ledger(tmp_path, [{'id': 5, 'stored_at': 100}, {'id': 9, 'stored_at': 200}, {'id': 'x'}])
    seen = {}
    html = recently_stored.build_recently_stored_html(str(tmp_path), lambda i: seen.update(i) or 'page')
    assert html == 'page' and seen['expense_ids'] == [9, 5] and seen['status'] == 'complete'
    assert seen['duplicate_expense_ids'] == []


def test_statement_report_layout_matches_the_verification_report():
    from finance import intake_report_page
    row = {'id': 7, 'cat_class': 'cat-church-facility', 'duplicate': False, 'vendor_key': 'k',
           'id_light': 'x', 'description': 'Check 11018', 'amount': '30.00', 'date': '2025-01-14',
           'reporting_category': 'Church Facility', 'human_verified': False}
    unc = dict(row, id=8, cat_class='cat-uncategorized', description='Check 2359')
    html = intake_report_page.transactions_table_html([row, unc], layout='statement_report')
    assert '<th>Description</th><th class="number">Signed Amount</th><th>Date</th>' in html
    assert 'Actions' not in html and 'Category</th>' not in html
    assert '<td class="number">-30.00</td>' in html
    assert html.index('Check 2359') < html.index('Check 11018')
