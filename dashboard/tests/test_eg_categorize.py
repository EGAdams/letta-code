"""EG Finances' Set Category write: EG's books only (finance/eg_categorize.py)."""
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from finance import eg_categorize
from finance.eg_categorize import EgCategorizer, SetCategoryRequest


class FakeCursor:
    def __init__(self, conn):
        self.conn = conn
        self._rows = []

    def execute(self, sql, params=()):
        self.conn.log.append((sql, params))
        if sql.startswith("SELECT DATABASE()"):
            self._rows = [{"db": self.conn.db}]
        elif sql.startswith("SELECT"):
            self._rows = self.conn.answers.pop(0)
        else:
            if self.conn.fail_on and self.conn.fail_on in sql:
                raise RuntimeError("database went away")
            self._rows = []

    def fetchall(self):
        return self._rows


class FakeConnection:
    def __init__(self, answers, db="eg_adams_finance", fail_on=None):
        self.answers = answers
        self.db = db
        self.fail_on = fail_on
        self.log = []
        self.committed = self.rolled_back = self.closed = False

    def cursor(self):
        return FakeCursor(self)

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


class FakeTaxonomy:
    NODES = {130: ("Food & Hospitality", "#FCD5B4", "#000000", "cat-food"),
             3: ("Personal", "#948A54", "#FFFFFF", "cat-personal")}

    def selectable_report_categories(self):
        return [SimpleNamespace(id=i, label=n[0]) for i, n in self.NODES.items()]

    def report_category_for(self, category_id):
        n = self.NODES.get(category_id)
        return SimpleNamespace(id=category_id, label=n[0]) if n else None

    def style_for(self, category_id):
        n = self.NODES.get(category_id, ("", "#BFBFBF", "#000000", "cat-uncategorized"))
        return SimpleNamespace(background=n[1], font=n[2], css_class=n[3])


class FakeVendorBook:
    def __init__(self, fail=False):
        self.saved = []
        self.fail = fail

    def resolve(self, description):
        return None

    def save(self, vendor_key, category_id, raw_description):
        if self.fail:
            raise OSError("read-only file system")
        self.saved.append((vendor_key, category_id, raw_description))


TXN = {"id": 1239, "transaction_date": date(2025, 1, 2), "amount": Decimal("-13.69"),
       "description": "PANERA BREAD #203346"}


def build(answers, db="eg_adams_finance", book=None, fail_on=None):
    conn = FakeConnection(answers, db=db, fail_on=fail_on)
    book = book or FakeVendorBook()
    return EgCategorizer(lambda: conn, "eg_adams_finance", FakeTaxonomy(), book), conn, book


def request(category="Food & Hospitality", key="panera_bread", txn=1239):
    return SetCategoryRequest(transaction_id=txn, reporting_category=category, vendor_key=key)


def writes(conn):
    return [(sql, params) for sql, params in conn.log if sql.startswith("UPDATE")]


def test_a_pick_sets_the_bank_row_its_one_expense_and_the_vendor_key():
    cat, conn, book = build([[TXN], [{"id": 592, "description": "PANERA BREAD"}]])

    res = cat.set_category(request())

    assert writes(conn) == [
        ("UPDATE transactions SET category_id = %s WHERE id = %s AND org_id = %s", (130, 1239, 3)),
        ("UPDATE expenses SET category_id = %s WHERE id = %s AND org_id = %s", (130, 592, 3)),
    ]
    expense_lookup = conn.log[4]
    assert expense_lookup[1] == (3, date(2025, 1, 2), Decimal("13.69"))  # unsigned
    assert "NOT IN ('PARENT', 'LINE_ITEM')" in expense_lookup[0]
    assert conn.committed and conn.closed and not conn.rolled_back
    assert book.saved == [("panera_bread", 130, "PANERA BREAD #203346")]
    assert res.ok and res.category == "Food & Hospitality" and res.bg == "#FCD5B4"
    assert res.expense_id == 592 and res.vendor_saved


def test_the_bank_row_is_locked_and_scoped_to_egs_org():
    cat, conn, _ = build([[TXN], []])
    cat.set_category(request())
    sql, params = conn.log[2]
    assert "WHERE id = %s AND org_id = %s FOR UPDATE" in sql and params == (1239, 3)
    assert conn.log[1][0] == "START TRANSACTION"


def test_several_same_day_same_amount_expenses_are_narrowed_by_description():
    cat, conn, _ = build([[TXN], [{"id": 590, "description": "OTHER"},
                                  {"id": 592, "description": "PANERA BREAD #203346"}]])
    res = cat.set_category(request())
    assert res.expense_id == 592
    assert writes(conn)[1][1] == (130, 592, 3)


@pytest.mark.parametrize("candidates, says", [
    ([], "no expense"),
    ([{"id": 1, "description": "A"}, {"id": 2, "description": "B"}], "no expense"),
    ([{"id": 1, "description": TXN["description"]}, {"id": 2, "description": TXN["description"]}],
     "2 expenses"),
])
def test_no_single_expense_means_none_is_touched_and_the_answer_says_so(candidates, says):
    cat, conn, _ = build([[TXN], candidates])
    res = cat.set_category(request())
    assert len(writes(conn)) == 1  # the bank row only
    assert res.expense_id is None and says in res.expense_note
    assert conn.committed


def test_uncategorized_clears_the_category_and_leaves_the_yaml_alone():
    cat, conn, book = build([[TXN], [{"id": 592, "description": "x"}]])
    res = cat.set_category(request("Uncategorized", key="panera_bread"))
    assert writes(conn)[0][1] == (None, 1239, 3)
    assert book.saved == [] and not res.vendor_saved
    assert res.category == "Uncategorized" and res.bg == "#BFBFBF"


def test_no_vendor_key_saves_the_category_only():
    cat, _, book = build([[TXN], []])
    res = cat.set_category(request(key=""))
    assert book.saved == [] and "no vendor key" in res.vendor_note


def test_a_yaml_failure_is_a_warning_beside_a_committed_category():
    cat, conn, _ = build([[TXN], [{"id": 592, "description": "x"}]], book=FakeVendorBook(fail=True))
    res = cat.set_category(request())
    assert conn.committed and res.ok and res.category_id == 130
    assert not res.vendor_saved and "read-only file system" in res.vendor_note


def test_a_failed_write_rolls_back_and_saves_no_vendor_key():
    cat, conn, book = build([[TXN], [{"id": 592, "description": "x"}]], fail_on="UPDATE expenses")
    with pytest.raises(RuntimeError):
        cat.set_category(request())
    assert conn.rolled_back and conn.closed and not conn.committed
    assert book.saved == []


def test_a_bank_row_outside_egs_org_is_not_found():
    cat, conn, _ = build([[]])
    with pytest.raises(LookupError):
        cat.set_category(request(txn=77))
    assert writes(conn) == [] and conn.rolled_back


def test_the_rol_books_are_refused_before_connecting():
    with pytest.raises(PermissionError):
        EgCategorizer(lambda: pytest.fail("connected"), "nonprofit_finance", FakeTaxonomy(),
                      FakeVendorBook())
    with pytest.raises(PermissionError):
        EgCategorizer(lambda: pytest.fail("connected"), "", FakeTaxonomy(), FakeVendorBook())


def test_a_connection_to_another_database_is_refused_before_any_write():
    cat, conn, _ = build([[TXN]], db="nonprofit_finance")
    with pytest.raises(PermissionError):
        cat.set_category(request())
    assert writes(conn) == [] and not conn.committed


def test_an_unknown_category_or_bad_vendor_key_is_refused_before_connecting():
    cat = EgCategorizer(lambda: pytest.fail("connected"), "eg_adams_finance", FakeTaxonomy(),
                        FakeVendorBook())
    with pytest.raises(ValueError, match="not one of EG's categories"):
        cat.set_category(request("Church Rent"))
    with pytest.raises(ValueError, match="vendor key"):
        cat.set_category(request(key="Panera Bread"))


@pytest.mark.parametrize("body", [
    {"transaction_id": 0, "reporting_category": "Personal"},
    {"transaction_id": 5, "reporting_category": ""},
    {"transaction_id": 5, "reporting_category": "Personal", "vendor_key": "x" * 81},
])
def test_malformed_requests_are_refused(body):
    with pytest.raises(ValidationError):
        SetCategoryRequest(**body)


def test_palette_lists_egs_categories_then_uncategorized():
    names = [c.name for c in eg_categorize.palette(FakeTaxonomy())]
    assert names == ["Food & Hospitality", "Personal", "Uncategorized"]
    assert eg_categorize.style_of(FakeTaxonomy(), None).bg == "#BFBFBF"
    assert eg_categorize.style_of(FakeTaxonomy(), 3).fg == "#FFFFFF"


@pytest.mark.parametrize("description, key", [
    ("Purchases and Adjustments PANERA BREAD 203346 P TAMPA", "panera_bread"),
    ("FL PANERA BREAD #203346", "panera_bread"),
    ("RACETRAC377 00003772 TAMPA", "racetrac"),
    ("7-ELEVEN 32685", "7_eleven"),
    ("TOTAL WINE & MORE", "total_wine"),
    ("", ""),
])
def test_suggest_vendor_key(description, key):
    assert eg_categorize.suggest_vendor_key(description) == key


def test_alias_regex_finds_the_words_spaced_or_not():
    import re
    pattern = eg_categorize.alias_regex("panera_bread")
    assert re.search(pattern, "PURCHASE PANERA BREAD #1", re.IGNORECASE)
    assert re.search(pattern, "PANERABREAD.COM", re.IGNORECASE)


def test_rol_format_vendor_book_round_trips_on_its_own_file(tmp_path):
    from finance import eg_books_service
    path = tmp_path / "eg_vendor_category.yaml"
    book = eg_books_service.RolFormatVendorBook(str(path))

    assert book.resolve("PANERA BREAD #203346") is None  # no file yet
    book.save("panera_bread", 130, "PANERA BREAD #203346")

    assert path.exists() and "panera_bread" in path.read_text()
    assert book.resolve("Purchases and Adjustments PANERA BREAD 99") == "panera_bread"
