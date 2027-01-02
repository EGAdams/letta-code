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


def test_category_write_rejects_a_different_org_before_connecting():
    cat = EgCategorizer(lambda: pytest.fail("connected"), "eg_adams_finance",
                        FakeTaxonomy(), FakeVendorBook())
    with pytest.raises(PermissionError):
        cat.set_category(SetCategoryRequest(org_id=1, transaction_id=1239,
                                            reporting_category="Personal"))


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


def test_a_save_keeps_the_files_header_and_a_second_save_keeps_it_once(tmp_path):
    from finance import eg_books_service
    path = tmp_path / "vendor_category_eg_taxes.yaml"
    header = "# Vendor keys for EG Adams' own books (org 3).\n#\n# Started empty.\n"
    path.write_text(header, encoding="utf-8")
    book = eg_books_service.RolFormatVendorBook(str(path))

    book.save("panera_bread", 130, "PANERA BREAD 1")
    book.save("tmobileauto_pay", 3, "TMOBILEAUTO PAY 800")

    text = path.read_text(encoding="utf-8")
    assert text.startswith(header) and text.count("Started empty.") == 1
    assert book.resolve("FL PANERA BREAD 2") == "panera_bread"
    assert book.resolve("TMOBILEAUTO PAY 800-937") == "tmobileauto_pay"


def test_rols_vendor_file_is_refused():
    from finance import eg_books_service
    with pytest.raises(PermissionError):
        eg_books_service.RolFormatVendorBook(eg_books_service.ROL_VENDOR_YAML_PATH)


def test_egs_vendor_file_comes_from_org_books(tmp_path):
    from finance import eg_books
    path = tmp_path / "org_books.json"
    path.write_text('{"3": {"database": "eg_adams_finance",'
                    ' "vendor_yaml": "tools/categorizer/vendor_category_eg_taxes.yaml"}}')
    assert eg_books.vendor_yaml_for_org(path, 3) == "tools/categorizer/vendor_category_eg_taxes.yaml"
    with pytest.raises(LookupError):
        eg_books.vendor_yaml_for_org(path, 1)


def test_eg_category_migration_is_idempotent_and_does_not_reassign_history():
    from pathlib import Path
    sql = Path(eg_categorize.__file__).parents[1] / "migrations" / "20261228_eg_org_categories.sql"
    # The statements only: the comments name the syntax the file must avoid.
    migration = "\n".join(line for line in sql.read_text(encoding="utf-8").splitlines()
                          if not line.lstrip().startswith("--"))
    assert "USE eg_adams_finance" in migration
    assert "eg_adams_finance.categories" in migration
    assert "WHERE existing.org_id = 3 AND existing.name = seed.name" in migration
    assert "UPDATE categories" not in migration
    assert "'EXPENSE'" in migration and "'INCOME'" in migration
    assert "'TRANSFER'" not in migration
    assert "ADD COLUMN IF NOT EXISTS" not in migration
    assert "CREATE INDEX IF NOT EXISTS" not in migration
    assert "org_id INT NULL" in migration


MIGRATION = "20261228_eg_org_categories.sql"
SEEDED = ["Groceries", "Restaurants/Food", "Gas/Fuel", "Auto/Transportation", "Housing/Utilities",
          "Internet Service", "T-Mobile/Mobile Phone Service", "Business Subscriptions/Software", "Web Hosting",
          "Business Supplies/Equipment", "Personal", "Income"]


def _statements(name):
    """A migration's own changes, one by one: SQLite has no server lock to take."""
    from pathlib import Path
    text = (Path(eg_categorize.__file__).parents[1] / "migrations" / name).read_text(encoding="utf-8")
    return [part for part in text.split(";\n\n") if "GET_LOCK" not in part]


@pytest.fixture
def seeded():
    """EG's table after the migration's own INSERT, run in SQLite (its ALTER and CREATE INDEX are MySQL's).

    It already holds an unowned "Personal", listed first, and a child whose label is its parent's."""
    import sqlite3
    from pathlib import Path

    from category_taxonomy import MySqlCategoryTaxonomy
    text = (Path(eg_categorize.__file__).parents[1] / "migrations" / MIGRATION).read_text(encoding="utf-8")
    code = "\n".join(line for line in text.splitlines() if not line.lstrip().startswith("--"))
    insert = next(part for part in code.split(";") if part.lstrip().startswith("INSERT"))
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute("ATTACH ':memory:' AS eg_adams_finance")
    db.execute("CREATE TABLE eg_adams_finance.categories (id INTEGER PRIMARY KEY, parent_id, name, kind, is_active,"
               " org_id, is_report_category, is_selectable, display_order, report_label, report_bg, report_fg,"
               " css_class, report_category_id)")
    db.executemany("INSERT INTO eg_adams_finance.categories (id, parent_id, name, kind, is_active,"
                   " is_report_category, is_selectable, display_order) VALUES (?, ?, ?, 'EXPENSE', 1, ?, ?, 0)",
                   [(3, None, "Personal", 1, 1), (190, None, "Gifts", 1, 1), (218, 190, "Right to Life", 0, 0)])
    db.execute(insert)

    class Cursor:
        def execute(self, sql, params=()):
            if "INFORMATION_SCHEMA" in sql:
                sql = "SELECT name AS COLUMN_NAME FROM pragma_table_info('categories', 'eg_adams_finance')"
            self.rows = [dict(row) for row in db.execute(sql, params)]

        def fetchall(self):
            return self.rows

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    class Connection(Cursor):
        def cursor(self):
            return Cursor()

    yield SimpleNamespace(db=db, insert=insert, taxonomy=MySqlCategoryTaxonomy(Connection, ttl_seconds=0, org_id=3))
    db.close()


def test_the_dialog_offers_the_twelve_seeded_categories_and_a_second_run_adds_none(seeded):
    before = [tuple(r) for r in seeded.db.execute("SELECT * FROM categories ORDER BY id")]
    seeded.db.execute(seeded.insert)
    assert [tuple(r) for r in seeded.db.execute("SELECT * FROM categories ORDER BY id")] == before
    assert [c.name for c in eg_categorize.palette(seeded.taxonomy)] == [*SEEDED, "Uncategorized"]
    old = seeded.db.execute("SELECT id, org_id FROM categories WHERE id IN (3, 190, 218)").fetchall()
    assert [r["org_id"] for r in old] == [None, None, None]


def test_added_categories_are_offered_just_before_personal_and_a_second_run_adds_none(seeded):
    for name in ("20270102_eg_gym_membership_category.sql", "20270102_eg_tithes_and_offering_category.sql",
                 "20270102_eg_liquid_cash_category.sql", "20270102_eg_medical_expense_category.sql"):
        insert, = _statements(name)
        seeded.db.execute(insert)
        seeded.db.execute(insert)
    at = SEEDED.index("Personal")
    choices = eg_categorize.palette(seeded.taxonomy)
    assert [c.name for c in choices] == [
        *SEEDED[:at], "Gym Membership", "Medical Expense", "Tithes and Offering", "Liquid Cash", *SEEDED[at:], "Uncategorized"]
    assert len({c.bg for c in choices}) == len(choices), "every square has its own color"


def test_income_is_split_by_payer_and_what_was_filed_under_it_stays_with_awm(seeded):
    was = seeded.db.execute("SELECT id FROM categories WHERE org_id = 3 AND name = 'Income'").fetchone()["id"]
    for _ in range(2):
        for statement in _statements("20270102_eg_awm_and_scorepro_income.sql"):
            seeded.db.execute(statement)
    choices = eg_categorize.palette(seeded.taxonomy)
    assert [c.name for c in choices] == [*SEEDED[:-1], "AWM Income", "ScorePro Income", "Uncategorized"]
    assert eg_categorize.style_of(seeded.taxonomy, was).name == "AWM Income"
    assert len({c.bg for c in choices}) == len(choices), "every square has its own color"


def test_running_the_first_file_again_after_the_split_does_not_bring_income_back(seeded):
    from pathlib import Path
    folder = Path(eg_categorize.__file__).parents[1] / "migrations"
    for statement in _statements("20270102_eg_awm_and_scorepro_income.sql"):
        seeded.db.execute(statement)
    before = [c.name for c in eg_categorize.palette(seeded.taxonomy)]
    code = "\n".join(line for line in (folder / MIGRATION).read_text(encoding="utf-8").splitlines()
                     if not line.lstrip().startswith("--"))
    seeded.db.execute(next(part for part in code.split(";") if part.lstrip().startswith("INSERT")))
    assert [c.name for c in eg_categorize.palette(seeded.taxonomy)] == before
    assert "Income" not in before


def test_three_bills_replace_housing_utilities_and_money_transfer_comes_last(seeded):
    if "excluded_from_nonprofit_totals" not in [r["name"] for r in seeded.db.execute("PRAGMA table_info(categories)")]:
        seeded.db.execute("ALTER TABLE categories ADD COLUMN excluded_from_nonprofit_totals INTEGER DEFAULT 0")
    for _ in range(2):
        for statement in _statements("20270102_eg_bills_and_money_transfer.sql"):
            seeded.db.execute(statement)
    at = SEEDED.index("Housing/Utilities")
    choices = eg_categorize.palette(seeded.taxonomy)
    assert [c.name for c in choices] == [
        *SEEDED[:at], "Gas Bill", "Electric Bill", "Water - Sewer Bill", *SEEDED[at + 1:],
        "Money Transfer", "Uncategorized"]
    assert len({c.bg for c in choices}) == len(choices), "every square has its own color"
    left_out = seeded.db.execute(
        "SELECT name FROM categories WHERE org_id = 3 AND excluded_from_nonprofit_totals = 1").fetchall()
    assert [r["name"] for r in left_out] == ["Money Transfer"]


def test_a_pick_is_always_written_as_egs_own_and_an_old_category_is_refused(seeded):
    own = seeded.db.execute("SELECT id FROM categories WHERE org_id = 3 AND name = 'Personal'").fetchone()["id"]
    conn = FakeConnection([[TXN], []])
    result = EgCategorizer(lambda: conn, "eg_adams_finance", seeded.taxonomy, FakeVendorBook()).set_category(
        request("Personal"))
    assert result.category_id == own != 3 and writes(conn)[0][1] == (own, 1239, 3)
    refusing = EgCategorizer(lambda: pytest.fail("connected"), "eg_adams_finance", seeded.taxonomy, FakeVendorBook())
    with pytest.raises(ValueError, match="not one of EG's categories"):
        refusing.set_category(request("Gifts"))
    assert eg_categorize.style_of(seeded.taxonomy, 218).name == "Gifts", "an old row keeps its label"


def test_every_category_file_takes_the_one_run_lock_before_it_changes_anything():
    from pathlib import Path
    files = sorted((Path(eg_categorize.__file__).parents[1] / "migrations").glob("*_eg_*.sql"))
    assert len(files) == 7
    for file in files:
        code = "\n".join(x for x in file.read_text(encoding="utf-8").splitlines() if not x.startswith("--"))
        changes = [code.index(word) for word in ("INSERT", "UPDATE", "PREPARE") if word in code]
        assert code.index("GET_LOCK('eg_adams_categories', 10)") < min(changes), file.name


def test_the_migration_gives_up_on_a_lock_and_says_how_to_undo_it():
    from pathlib import Path
    text = (Path(eg_categorize.__file__).parents[1] / "migrations" / MIGRATION).read_text(encoding="utf-8")
    assert text.index("\nSET SESSION lock_wait_timeout = 10;") < text.index("\nPREPARE")
    undo = text[text.index("-- UNDO"):]
    assert undo.index("Refile") < undo.index("Delete the seeds") < undo.index("DROP INDEX") < undo.index("DROP COLUMN")


def test_before_the_migration_the_month_page_works_and_the_dialog_says_what_is_missing(monkeypatch):
    from finance import eg_books, eg_books_service
    old = {"id": 3, "parent_id": None, "name": "Personal", "is_active": 1, "is_report_category": 1, "is_selectable": 1}

    class Connection:
        def cursor(self):
            return self

        def execute(self, sql):
            self.rows = [{"COLUMN_NAME": name} for name in old] if "INFORMATION_SCHEMA" in sql else [old]

        def fetchall(self):
            return self.rows

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

    row = eg_books.TransactionRow(id=1, date="2025-01-02", description="X", type="DEBIT", category="",
                                  account="", amount="-1.00", category_id=3)
    detail = eg_books.MonthDetail(key="2025-01", label="January 2025", org_id=3, database="eg_adams_finance",
                                  expenses=[], transactions=[row], expense_total="0.00", debit_total="-1.00",
                                  credit_total="0.00")
    monkeypatch.setattr(eg_books_service, "_connector", lambda autocommit: (Connection, "eg_adams_finance"))
    monkeypatch.setattr(eg_books_service, "build_reader", lambda: SimpleNamespace(month=lambda _key: detail))
    monkeypatch.setattr(eg_books_service, "build_vendor_book", FakeVendorBook)

    assert eg_books_service.month("2025-01")["transactions"][0]["category"] == "Personal"
    with pytest.raises(RuntimeError, match="run the category migration"):
        eg_books_service.categories()


def test_a_statement_debit_is_filed_by_its_expense_id_and_no_bank_row_is_touched():
    cat, conn, book = build([[{"id": 71, "description": "GYM"}]])
    res = cat.set_category(SetCategoryRequest(
        expense_id=71, reporting_category="Personal", vendor_key="gym"))
    assert writes(conn) == [
        ("UPDATE expenses SET category_id = %s WHERE id = %s AND org_id = %s", (3, 71, 3))]
    assert conn.log[2][1] == (71, 3) and conn.committed
    assert res.transaction_id is None and res.expense_id == 71
    assert book.saved == [("gym", 3, "GYM")]


def test_an_expense_outside_egs_org_is_not_found():
    cat, conn, _ = build([[]])
    with pytest.raises(LookupError):
        cat.set_category(SetCategoryRequest(expense_id=71, reporting_category="Personal"))
    assert conn.rolled_back and writes(conn) == []


@pytest.mark.parametrize("ids", [{}, {"transaction_id": 1, "expense_id": 2}])
def test_a_pick_names_exactly_one_row(ids):
    with pytest.raises(ValidationError):
        SetCategoryRequest(reporting_category="Personal", **ids)
