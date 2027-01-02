"""Composition root for the EG Finances tab's routes.

finance/eg_books.py holds the read-only reader and knows nothing about where
the books live; this module names the concretes: PyMySQL, the login the
dashboard's unit loads from ~/.config/mazda/finance-db.env (read through
rol_finances' own settings object, so there is one place that parses it), and
the org map that says which database is org 3's.

The routes import this module directly rather than reaching for `srv.` names
(see tests/test_http_app_ports.py). A reader is built per request, so a
changed org map or login is seen without a restart.
"""
import contextlib
import io
import os
import sys
from pathlib import Path

from paths import ROL_FINANCES_DIR

from . import eg_books, eg_categorize
from .eg_bank_attribution import load_bank_attribution

RECEIPT_PARSING_TOOLS = os.path.join(ROL_FINANCES_DIR, 'receipt_parsing_tools')
ORG_BOOKS_MAP_PATH = os.path.join(ROL_FINANCES_DIR, 'e_two_e_processing', 'org_books.json')
# ROL's vendor keys. EG's are a file of their own, named for org 3 in
# org_books.json (vendor_category_eg_taxes.yaml): a key EG files under
# "Personal" must never teach ROL's categorizer anything, so this one is refused.
ROL_VENDOR_YAML_PATH = os.path.join(ROL_FINANCES_DIR, 'tools', 'categorizer', 'vendor_category.yaml')
BANK_ACCOUNTS_PATH = Path(__file__).with_name('eg_bank_accounts.json')


def _connector(autocommit: bool):
    """(connect, database) for org 3's own books, named by the org map."""
    import pymysql
    import pymysql.cursors
    if RECEIPT_PARSING_TOOLS not in sys.path:
        sys.path.insert(0, RECEIPT_PARSING_TOOLS)
    from app.db.pool import settings  # type: ignore
    database = eg_books.database_for_org(ORG_BOOKS_MAP_PATH, eg_books.EG_ORG_ID)

    def connect():
        return pymysql.connect(
            host=settings.host, port=int(settings.port), user=settings.user,
            password=settings.password, database=database, charset='utf8mb4',
            cursorclass=pymysql.cursors.DictCursor, autocommit=autocommit)

    return connect, database


def build_reader() -> eg_books.EgBooksReader:
    connect, database = _connector(autocommit=True)
    attribution = load_bank_attribution(BANK_ACCOUNTS_PATH)
    return eg_books.EgBooksReader(connect, database, statement_bank=attribution.bank_for)


def build_taxonomy():
    """EG's own categories table, read the way ROL's dialog reads ROL's."""
    from category_taxonomy import MySqlCategoryTaxonomy
    connect, _ = _connector(autocommit=True)
    return MySqlCategoryTaxonomy(connect, ttl_seconds=0, org_id=eg_books.EG_ORG_ID)


class RolFormatVendorBook:
    """EG's vendor-key file, written by rol_finances' own VendorCategoryStore.

    One store per call, so a hand edit to the file is never overwritten from a
    stale cache. The store prints when a key isn't found; that chatter is
    swallowed rather than left in the dashboard's log. The store rewrites the
    whole file and keeps no comments, so the file's header -- what the file is
    and why it is separate -- is read before a save and put back after it.
    ROL's own vendor_category.yaml is refused.
    """

    def __init__(self, path: str):
        self._path = Path(path)
        if self._path.resolve() == Path(ROL_VENDOR_YAML_PATH).resolve():
            raise PermissionError("EG's vendor keys are never written to ROL's vendor_category.yaml")

    def _store(self):
        if ROL_FINANCES_DIR not in sys.path:
            sys.path.insert(0, ROL_FINANCES_DIR)
        from tools.categorizer.VendorCategoryStore import VendorCategoryStore  # type: ignore
        return VendorCategoryStore(path=self._path)

    def _header(self) -> str:
        """The comment lines before the first vendor section."""
        if not self._path.exists():
            return ""
        header = []
        for line in self._path.read_text(encoding="utf-8").splitlines(keepends=True):
            if line.startswith("# /////") or not line.startswith("#"):
                break
            header.append(line)
        return "".join(header)

    def resolve(self, description: str):
        if not self._path.exists():
            return None
        with contextlib.redirect_stdout(io.StringIO()):
            return self._store().resolve_vendor_key(description)

    def save(self, vendor_key: str, category_id: int, raw_description: str) -> None:
        header = self._header()
        store = self._store()  # puts rol_finances on sys.path first
        from tools.categorizer.VendorCategoryEntry import VendorCategoryEntry  # type: ignore
        with contextlib.redirect_stdout(io.StringIO()):
            store.upsert(VendorCategoryEntry(
                name=vendor_key, base=vendor_key, vendor_key=vendor_key, category_id=category_id,
                raw_descriptions=[raw_description] if raw_description else None))
            store.add_alias(vendor_key, eg_categorize.alias_regex(vendor_key))
        body = self._path.read_text(encoding="utf-8")
        if header and not body.startswith(header):
            self._path.write_text(header + "\n" + body, encoding="utf-8")


def build_vendor_book() -> RolFormatVendorBook:
    """Org 3's own vendor-key file, as org_books.json names it."""
    relative = eg_books.vendor_yaml_for_org(ORG_BOOKS_MAP_PATH, eg_books.EG_ORG_ID)
    return RolFormatVendorBook(os.path.join(ROL_FINANCES_DIR, relative))


def months(org_id=eg_books.EG_ORG_ID) -> dict:
    """GET /api/eg-finance/months: EG's years and months, with counts and totals."""
    eg_books.validate_eg_org_id(org_id)
    return build_reader().months().model_dump()


def month(month_key: str, org_id=eg_books.EG_ORG_ID) -> dict:
    """GET /api/eg-finance/month?month=YYYY-MM: that month's expenses and bank rows,
    each bank row painted by EG's categories and offered a vendor key."""
    eg_books.validate_eg_org_id(org_id)
    detail = build_reader().month(month_key)
    taxonomy = build_taxonomy()
    book = build_vendor_book()
    attribution = load_bank_attribution(BANK_ACCOUNTS_PATH)
    for row in detail.transactions:
        row.bank = row.bank or attribution.bank_for(row.source_file)
        style = eg_categorize.style_of(taxonomy, row.category_id)
        row.category, row.cls, row.bg, row.fg = style.name, style.cls, style.bg, style.fg
        try:
            known = book.resolve(row.description)
        except Exception:
            known = None
        row.suggested_vendor_key = known or eg_categorize.suggest_vendor_key(row.description)
    return detail.model_dump()


def categories(org_id=eg_books.EG_ORG_ID) -> dict:
    """GET /api/eg-finance/categories: the Set Category dialog's squares."""
    eg_books.validate_eg_org_id(org_id)
    return {'categories': [c.model_dump() for c in eg_categorize.palette(build_taxonomy())]}


def set_category(payload: dict) -> dict:
    """POST /api/eg-finance/set-category: file one bank row (and its expense) in EG's books."""
    eg_books.validate_eg_org_id(payload.get('org_id', eg_books.EG_ORG_ID))
    request = eg_categorize.SetCategoryRequest.model_validate(payload)
    connect, database = _connector(autocommit=False)
    categorizer = eg_categorize.EgCategorizer(connect, database, build_taxonomy(), build_vendor_book())
    return categorizer.set_category(request).model_dump()
