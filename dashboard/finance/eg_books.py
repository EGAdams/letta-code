"""EG's own books for the EG Finances tab: read-only, by year and month.

EG Adams' records (org 3) left nonprofit_finance on 2026-12-11 for a database of
their own, so ROL Finance no longer shows them. Which database that is stays data
in rol_finances' ``e_two_e_processing/org_books.json``; this module reads it
rather than naming it, and refuses to read anything if org 3 is not listed there
(falling back to the ROL books would show ROL's figures under EG's name).

Read-only is enforced here, not trusted to grants: every query runs on a
``READ ONLY`` session and must be a single SELECT. Account numbers leave this
module as their last four digits only.

Two GET routes use it (http_app/get_routes.py):
    /api/eg-finance/months              years, and each month's counts and totals
    /api/eg-finance/month?month=YYYY-MM that month's expenses and bank transactions

An imported bank statement files its deposits in ``transactions`` but its debits
only in ``expenses``. Given a way to tell which bank a statement file belongs to,
the reader shows those debits as bank rows too: no ``id``, an ``expense_id``, and
a negative amount. One that also has a row in ``transactions`` is shown once.

Writing a category is finance/eg_categorize.py's job, not this reader's.
"""
from __future__ import annotations

import calendar
import json
import re
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable, Optional, Protocol

from pydantic import BaseModel, Field

EG_ORG_ID = 3
ROL_ORG_ID = 1
MONTH_KEY = re.compile(r"^(\d{4})-(0[1-9]|1[0-2])$")


def validate_eg_org_id(org_id: int | str | None = EG_ORG_ID) -> int:
    """Fail closed when a caller tries to use EG's endpoints for another org."""
    try:
        value = int(org_id) if org_id is not None else EG_ORG_ID
    except (TypeError, ValueError):
        raise ValueError("org_id must be an integer")
    if value != EG_ORG_ID:
        raise PermissionError(
            f"EG Finance is scoped to org {EG_ORG_ID}; org {value} belongs to another book"
        )
    return value


class ICursor(Protocol):
    def execute(self, sql: str, params: tuple = ...) -> Any: ...
    def fetchall(self) -> Any: ...


class IConnection(Protocol):
    def cursor(self) -> Any: ...
    def close(self) -> None: ...


class MonthSummary(BaseModel):
    key: str
    year: int
    month: int
    label: str
    expense_count: int
    expense_total: str
    transaction_count: int
    debit_total: str
    credit_total: str


class YearSummary(BaseModel):
    year: int
    expense_count: int
    expense_total: str
    transaction_count: int
    months: list[MonthSummary]


class BooksIndex(BaseModel):
    org_id: int
    database: str
    years: list[YearSummary]


class ExpenseRow(BaseModel):
    id: int
    date: str
    description: str
    category: str
    method: str
    role: str
    amount: str
    human_verified: bool


class TransactionRow(BaseModel):
    # None for a statement debit that is stored only as an expense; expense_id names it.
    id: Optional[int] = None
    expense_id: Optional[int] = None
    date: str
    description: str
    type: str
    category: str
    account: str
    amount: str
    category_id: Optional[int] = None
    # How the Verified Transactions window paints the row, and the vendor key
    # its Set Category dialog offers first. Filled in by the service, which
    # holds EG's taxonomy and vendor-key file; this reader knows neither.
    cls: str = "cat-uncategorized"
    bg: str = "#BFBFBF"
    fg: str = "#000000"
    suggested_vendor_key: str = ""
    # Optional statement attribution. Older EG rows do not carry it; the UI
    # deliberately keeps those rows in the default tab rather than guessing.
    bank: str = ""
    bank_name: str = ""
    source_file: str = Field(default="", exclude=True)


class MonthDetail(BaseModel):
    key: str
    label: str
    org_id: int
    database: str
    expenses: list[ExpenseRow]
    transactions: list[TransactionRow]
    expense_total: str
    debit_total: str
    credit_total: str


def database_for_org(map_path: Path, org_id: int = EG_ORG_ID) -> str:
    """The org's own database from org_books.json; raises when it keeps none."""
    raw = json.loads(Path(map_path).read_text(encoding="utf-8"))
    entry = raw.get(str(org_id))
    database = entry.get("database") if isinstance(entry, dict) else None
    if not database:
        raise LookupError(f"org {org_id} has no books of its own in {map_path}")
    return str(database)


def vendor_yaml_for_org(map_path: Path, org_id: int = EG_ORG_ID) -> str:
    """The org's own vendor-key file (relative to rol_finances) from org_books.json."""
    raw = json.loads(Path(map_path).read_text(encoding="utf-8"))
    entry = raw.get(str(org_id))
    vendor_yaml = entry.get("vendor_yaml") if isinstance(entry, dict) else None
    if not vendor_yaml:
        raise LookupError(f"org {org_id} has no vendor-key file of its own in {map_path}")
    return str(vendor_yaml)


def parse_month_key(key: str) -> tuple[int, int]:
    match = MONTH_KEY.match(key or "")
    if not match:
        raise ValueError("month must look like 2025-01")
    return int(match.group(1)), int(match.group(2))


def month_label(year: int, month: int) -> str:
    return f"{calendar.month_name[month]} {year}"


def mask_account(account: Any) -> str:
    digits = re.sub(r"\D", "", str(account or ""))
    return f"••{digits[-4:]}" if digits else ""


def _money(value: Any) -> str:
    return f"{Decimal(str(value or 0)):.2f}"


def _day(value: Any) -> str:
    return value.isoformat() if isinstance(value, date) else str(value or "")


def _source_file(value: Any) -> str:
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError:
            return ""
    return str(value.get("source_file") or "") if isinstance(value, dict) else ""


class EgBooksReader:
    """Reads one org's own books through an injected connection factory."""

    def __init__(self, connect: Callable[[], IConnection], database: str, org_id: int = EG_ORG_ID,
                 statement_bank: Optional[Callable[[str], str]] = None):
        self._connect = connect
        self._database = database
        self._org_id = validate_eg_org_id(org_id)
        self._statement_bank = statement_bank

    def _select(self, sql: str, params: tuple = ()) -> list[dict]:
        if not sql.lstrip().upper().startswith("SELECT") or ";" in sql:
            raise PermissionError("EG books are read with a single SELECT only")
        conn = self._connect()
        try:
            cur = conn.cursor()
            cur.execute("SET SESSION TRANSACTION READ ONLY")
            cur.execute(sql, params)
            return list(cur.fetchall() or [])
        finally:
            conn.close()

    def _statement_debits(self, first: Optional[date] = None,
                          last: Optional[date] = None) -> list[TransactionRow]:
        """Debits from EG's bank statements that have no row in ``transactions``."""
        if self._statement_bank is None:
            return []
        span, params = ("", (self._org_id,)) if first is None else (
            " AND e.expense_date BETWEEN %s AND %s", (self._org_id, first, last))
        rows = self._select(
            "SELECT e.id, e.expense_date, e.description, e.amount, e.category_id, e.source_file,"
            " c.name AS category"
            " FROM expenses e LEFT JOIN categories c ON c.id = e.category_id"
            " WHERE e.org_id = %s AND e.expense_date IS NOT NULL AND e.source_file IS NOT NULL"
            " AND COALESCE(e.expense_role, '') NOT IN ('PARENT', 'LINE_ITEM')" + span +
            " AND NOT EXISTS (SELECT 1 FROM transactions t WHERE t.org_id = e.org_id"
            " AND t.transaction_date = e.expense_date AND t.amount = -e.amount"
            " AND t.description = e.description)"
            " ORDER BY e.expense_date, e.id", params)
        debits = []
        for r in rows:
            source_file = str(r.get("source_file") or "")
            bank = self._statement_bank(source_file)
            if not bank:
                continue  # a receipt, or an account EG has not named
            debits.append(TransactionRow(
                expense_id=int(r["id"]), date=_day(r.get("expense_date")),
                description=str(r.get("description") or ""), type="DEBIT",
                category=str(r.get("category") or ""), account="",
                amount=_money(-Decimal(str(r.get("amount") or 0))),
                category_id=(int(r["category_id"]) if r.get("category_id") is not None else None),
                bank=bank, source_file=source_file))
        return debits

    def months(self) -> BooksIndex:
        expenses = self._select(
            "SELECT DATE_FORMAT(expense_date, '%%Y-%%m') AS ym, COUNT(*) AS n,"
            " COALESCE(SUM(CASE WHEN expense_role = 'LINE_ITEM' THEN 0 ELSE amount END), 0) AS total"
            " FROM expenses WHERE org_id = %s AND expense_date IS NOT NULL GROUP BY ym",
            (self._org_id,))
        transactions = self._select(
            "SELECT DATE_FORMAT(transaction_date, '%%Y-%%m') AS ym, COUNT(*) AS n,"
            " COALESCE(SUM(CASE WHEN transaction_type = 'CREDIT' THEN amount ELSE 0 END), 0) AS credits,"
            " COALESCE(SUM(CASE WHEN transaction_type = 'CREDIT' THEN 0 ELSE amount END), 0) AS debits"
            " FROM transactions WHERE org_id = %s AND transaction_date IS NOT NULL GROUP BY ym",
            (self._org_id,))
        by_expense = {row["ym"]: row for row in expenses}
        by_transaction = {row["ym"]: dict(row) for row in transactions}
        for debit in self._statement_debits():
            row = by_transaction.setdefault(debit.date[:7], {"n": 0, "debits": 0, "credits": 0})
            row["n"] += 1
            row["debits"] = Decimal(str(row["debits"])) + Decimal(debit.amount)
        years: dict[int, list[MonthSummary]] = {}
        for key in sorted(set(by_expense) | set(by_transaction)):
            year, month = parse_month_key(key)
            exp = by_expense.get(key, {})
            txn = by_transaction.get(key, {})
            years.setdefault(year, []).append(MonthSummary(
                key=key, year=year, month=month, label=month_label(year, month),
                expense_count=int(exp.get("n", 0)), expense_total=_money(exp.get("total")),
                transaction_count=int(txn.get("n", 0)),
                debit_total=_money(txn.get("debits")), credit_total=_money(txn.get("credits"))))
        return BooksIndex(org_id=self._org_id, database=self._database, years=[
            YearSummary(
                year=year, months=months,
                expense_count=sum(m.expense_count for m in months),
                expense_total=_money(sum(Decimal(m.expense_total) for m in months)),
                transaction_count=sum(m.transaction_count for m in months))
            for year, months in sorted(years.items())])

    def month(self, key: str) -> MonthDetail:
        year, month = parse_month_key(key)
        first = date(year, month, 1)
        last = date(year, month, calendar.monthrange(year, month)[1])
        expense_rows = self._select(
            "SELECT e.id, e.expense_date, e.description, e.method, e.expense_role, e.amount,"
            " e.human_verified, c.name AS category"
            " FROM expenses e LEFT JOIN categories c ON c.id = e.category_id"
            " WHERE e.org_id = %s AND e.expense_date BETWEEN %s AND %s"
            " ORDER BY e.expense_date, e.id",
            (self._org_id, first, last))
        transaction_rows = self._select(
            "SELECT t.id, t.transaction_date, t.description, t.transaction_type, t.account_number,"
            " t.amount, t.category_id, t.raw_data, c.name AS category"
            " FROM transactions t LEFT JOIN categories c ON c.id = t.category_id"
            " WHERE t.org_id = %s AND t.transaction_date BETWEEN %s AND %s"
            " ORDER BY t.transaction_date, t.id",
            (self._org_id, first, last))
        expenses = [ExpenseRow(
            id=int(r["id"]), date=_day(r.get("expense_date")), description=str(r.get("description") or ""),
            category=str(r.get("category") or ""), method=str(r.get("method") or ""),
            role=str(r.get("expense_role") or ""), amount=_money(r.get("amount")),
            human_verified=bool(r.get("human_verified"))) for r in expense_rows]
        transactions = [TransactionRow(
            id=int(r["id"]), date=_day(r.get("transaction_date")), description=str(r.get("description") or ""),
            type=str(r.get("transaction_type") or ""), category=str(r.get("category") or ""),
            account=mask_account(r.get("account_number")), amount=_money(r.get("amount")),
            category_id=(int(r["category_id"]) if r.get("category_id") is not None else None),
            source_file=_source_file(r.get("raw_data")))
            for r in transaction_rows]
        transactions = sorted(transactions + self._statement_debits(first, last), key=lambda t: t.date)
        return MonthDetail(
            key=key, label=month_label(year, month), org_id=self._org_id, database=self._database,
            expenses=expenses, transactions=transactions,
            expense_total=_money(sum(Decimal(e.amount) for e in expenses if e.role != "LINE_ITEM")),
            debit_total=_money(sum(Decimal(t.amount) for t in transactions if t.type != "CREDIT")),
            credit_total=_money(sum(Decimal(t.amount) for t in transactions if t.type == "CREDIT")))
