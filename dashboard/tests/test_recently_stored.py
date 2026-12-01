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
