"""Composition root for the EG Finances tab's two GET routes.

finance/eg_books.py holds the read-only reader and knows nothing about where
the books live; this module names the concretes: PyMySQL, the login the
dashboard's unit loads from ~/.config/mazda/finance-db.env (read through
rol_finances' own settings object, so there is one place that parses it), and
the org map that says which database is org 3's.

The routes import this module directly rather than reaching for `srv.` names
(see tests/test_http_app_ports.py). A reader is built per request, so a
changed org map or login is seen without a restart.
"""
import os
import sys

from paths import ROL_FINANCES_DIR

from . import eg_books

RECEIPT_PARSING_TOOLS = os.path.join(ROL_FINANCES_DIR, 'receipt_parsing_tools')
ORG_BOOKS_MAP_PATH = os.path.join(ROL_FINANCES_DIR, 'e_two_e_processing', 'org_books.json')


def build_reader() -> eg_books.EgBooksReader:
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
            cursorclass=pymysql.cursors.DictCursor, autocommit=True)

    return eg_books.EgBooksReader(connect, database)


def months() -> dict:
    """GET /api/eg-finance/months: EG's years and months, with counts and totals."""
    return build_reader().months().model_dump()


def month(month_key: str) -> dict:
    """GET /api/eg-finance/month?month=YYYY-MM: that month's expenses and bank rows."""
    return build_reader().month(month_key).model_dump()
