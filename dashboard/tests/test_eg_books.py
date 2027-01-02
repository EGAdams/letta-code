"""EG Finances: EG's own books by year and month, read-only (finance/eg_books.py)."""
import json
from datetime import date
from decimal import Decimal

import pytest

from finance import eg_books


class FakeCursor:
    def __init__(self, log, answers):
        self.log = log
        self.answers = answers
        self._rows = []

    def execute(self, sql, params=()):
        self.log.append((sql, params))
        self._rows = self.answers.pop(0) if sql.startswith("SELECT") else []

    def fetchall(self):
        return self._rows


class FakeConnection:
    def __init__(self, log, answers):
        self.log = log
        self.answers = answers
        self.closed = False

    def cursor(self):
        return FakeCursor(self.log, self.answers)

    def close(self):
        self.closed = True


def reader(answers):
    log, conns = [], []

    def connect():
        conn = FakeConnection(log, answers)
        conns.append(conn)
        return conn

    return eg_books.EgBooksReader(connect, "eg_adams_finance"), log, conns


def test_months_groups_by_year_with_counts_and_totals():
    books, log, conns = reader([
        [{"ym": "2024-12", "n": 27, "total": Decimal("410.50")},
         {"ym": "2025-01", "n": 32, "total": Decimal("1200.00")}],
        [{"ym": "2025-01", "n": 33, "credits": Decimal("50.00"), "debits": Decimal("-900.25")}],
    ])

    index = books.months()

    assert [y.year for y in index.years] == [2024, 2025]
    dec, jan = index.years[0].months[0], index.years[1].months[0]
    assert (dec.label, dec.expense_count, dec.expense_total, dec.transaction_count) == (
        "December 2024", 27, "410.50", 0)
    assert (jan.key, jan.debit_total, jan.credit_total) == ("2025-01", "-900.25", "50.00")
    assert index.years[1].expense_total == "1200.00"
    assert all(c.closed for c in conns)
    assert all(params == (3,) for sql, params in log if sql.startswith("SELECT"))


def test_every_query_runs_on_a_read_only_session():
    books, log, _ = reader([[], []])
    books.months()
    selects = [i for i, (sql, _) in enumerate(log) if sql.startswith("SELECT")]
    for i in selects:
        assert log[i - 1][0] == "SET SESSION TRANSACTION READ ONLY"


def test_month_lists_rows_masks_accounts_and_keeps_line_items_out_of_the_total():
    books, log, _ = reader([
        [{"id": 1, "expense_date": date(2025, 1, 3), "description": "Kroger", "method": "CARD",
          "expense_role": "PARENT", "amount": Decimal("30.00"), "human_verified": 1, "category": "Personal"},
         {"id": 2, "expense_date": date(2025, 1, 3), "description": "milk", "method": "CARD",
          "expense_role": "LINE_ITEM", "amount": Decimal("30.00"), "human_verified": 0, "category": None}],
        [{"id": 9, "transaction_date": date(2025, 1, 5), "description": "DEPOSIT", "transaction_type": "CREDIT",
          "account_number": "1234-5678-9012", "amount": Decimal("100.00"), "category": None},
         {"id": 10, "transaction_date": date(2025, 1, 6), "description": "KROGER", "transaction_type": "DEBIT",
          "account_number": None, "amount": Decimal("-30.00"), "category": None}],
    ])

    month = books.month("2025-01")

    assert month.label == "January 2025"
    assert month.expense_total == "30.00"
    assert (month.credit_total, month.debit_total) == ("100.00", "-30.00")
    assert month.transactions[0].account == "••9012"
    assert month.transactions[1].account == ""
    assert "1234" not in json.dumps(month.model_dump())
    first_params = [p for sql, p in log if sql.startswith("SELECT")][0]
    assert first_params == (3, date(2025, 1, 1), date(2025, 1, 31))


@pytest.mark.parametrize("key", ["", "2025-13", "2025-1", "2025-01; DROP TABLE expenses", "../x"])
def test_month_refuses_a_malformed_key_before_connecting(key):
    books, log, conns = reader([])
    with pytest.raises(ValueError):
        books.month(key)
    assert conns == []


def test_reader_refuses_anything_but_one_select():
    books, _, conns = reader([])
    with pytest.raises(PermissionError):
        books._select("DELETE FROM expenses")
    with pytest.raises(PermissionError):
        books._select("SELECT 1; DELETE FROM expenses")
    assert conns == []


def test_database_comes_from_org_books_and_an_unlisted_org_is_refused(tmp_path):
    path = tmp_path / "org_books.json"
    path.write_text(json.dumps({"_comment": "x", "3": {"database": "eg_adams_finance", "vendor_yaml": "y"}}))
    assert eg_books.database_for_org(path, 3) == "eg_adams_finance"
    with pytest.raises(LookupError):
        eg_books.database_for_org(path, 1)


def test_eg_category_reads_reject_rol_org():
    with pytest.raises(PermissionError, match="scoped to org 3"):
        eg_books.validate_eg_org_id(1)


def test_eg_category_reads_accept_eg_org_and_string_form():
    assert eg_books.validate_eg_org_id("3") == 3


def test_the_month_route_names_the_bank_but_never_the_statement_file(monkeypatch):
    from types import SimpleNamespace

    from finance import eg_books_service
    from finance.eg_bank_attribution import MappedBankAttribution
    row = {"transaction_date": date(2025, 1, 5), "transaction_type": "DEBIT", "amount": Decimal("-1.00")}
    books, _, _ = reader([[], [
        {**row, "id": 1, "raw_data": json.dumps({"source_file": "/statements/private-name-0000.pdf"})},
        {**row, "id": 2, "raw_data": {"source_file": "private-name-9999.pdf"}},
        {**row, "id": 3, "raw_data": "not json: private-name"},
        {**row, "id": 4, "raw_data": None}]])
    monkeypatch.setattr(eg_books_service, "build_reader", lambda: books)
    monkeypatch.setattr(eg_books_service, "build_taxonomy",
                        lambda: SimpleNamespace(report_category_for=lambda _id: None))
    monkeypatch.setattr(eg_books_service, "build_vendor_book",
                        lambda: SimpleNamespace(resolve=lambda _description: None))
    monkeypatch.setattr(eg_books_service, "load_bank_attribution",
                        lambda _path: MappedBankAttribution({"0000": "Chase"}))

    month = eg_books_service.month("2025-01")

    assert [t["bank"] for t in month["transactions"]] == ["Chase", "", "", ""]
    said = json.dumps(month)
    assert "private-name" not in said and "source_file" not in said and "raw_data" not in said


@pytest.mark.parametrize("org_id", [1, "1"])
def test_january_reader_rejects_rol_before_connecting(org_id):
    def connect():
        pytest.fail("EG reader attempted to connect for ROL")

    with pytest.raises(PermissionError, match="scoped to org 3"):
        eg_books.EgBooksReader(connect, "eg_adams_finance", org_id).month("2025-01")


STATEMENT = "/archive/chase_0000_january_05__february_04.pdf"
DEBITS = [
    {"id": 71, "expense_date": date(2025, 2, 3), "description": "GYM", "amount": Decimal("20.00"),
     "category_id": None, "category": None, "source_file": STATEMENT},
    {"id": 72, "expense_date": date(2025, 2, 3), "description": "LUNCH", "amount": Decimal("9.00"),
     "category_id": None, "category": None, "source_file": "/receipts/lunch.pdf"}]


def statement_reader(answers):
    from finance.eg_bank_attribution import MappedBankAttribution
    books, log, _ = reader(answers)
    books._statement_bank = MappedBankAttribution({"0000": "Chase"}).bank_for
    return books, log


def test_a_statement_debit_kept_only_as_an_expense_is_shown_as_a_bank_row():
    books, log = statement_reader([[], [
        {"id": 5, "transaction_date": date(2025, 2, 7), "description": "PAY", "transaction_type": "CREDIT",
         "account_number": "0000", "amount": Decimal("50.00")}], DEBITS])

    month = books.month("2025-02")

    assert [(t.id, t.expense_id, t.amount, t.type, t.bank) for t in month.transactions] == [
        (None, 71, "-20.00", "DEBIT", "Chase"), (5, None, "50.00", "CREDIT", "")]
    assert (month.debit_total, month.credit_total) == ("-20.00", "50.00")
    sql, params = log[-1]
    assert "NOT EXISTS" in sql  # one that also has a bank row is shown once
    assert params == (3, date(2025, 2, 1), date(2025, 2, 28))


def test_the_months_list_counts_statement_debits_too():
    books, _ = statement_reader([
        [{"ym": "2025-02", "n": 2, "total": Decimal("29.00")}], [], DEBITS])
    february = books.months().years[0].months[0]
    assert (february.transaction_count, february.debit_total, february.credit_total) == (1, "-20.00", "0.00")
