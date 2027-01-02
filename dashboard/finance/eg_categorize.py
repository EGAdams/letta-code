"""Set Category for EG's own books: one bank row, its one expense, EG's vendor key.

The EG Finances tab's Verified Transactions window copies the look of a ROL
report's Set Category dialog, but none of its endpoints: those write to
nonprofit_finance and repaint ROL's report.html. This is EG's write path, and it
writes only to EG's database (refused outright if handed ``nonprofit_finance``)
and only to rows whose org_id is EG's.

A pick does three things, in this order:
    1. the bank transaction's category_id (by id AND org_id);
    2. the one expense recorded from that bank row -- same org, same date, the
       same amount unsigned, narrowed by an equal description when the date and
       amount alone match more than one; when it still isn't exactly one, no
       expense is touched and the answer says why;
    3. EG's vendor-key yaml (a file of its own, never ROL's vendor_category.yaml),
       when a category was picked and a vendor key given.
A statement debit that is stored only as an expense has no bank row: it is named
by ``expense_id`` instead, and the pick files that one expense (then 3).
1 and 2 commit together or not at all. 3 is a separate file: a failure there is
reported as a warning beside a committed category, never as a lost one.

Picking "Uncategorized" clears the category and leaves the yaml alone.
"""
from __future__ import annotations

import re
from decimal import Decimal
from typing import Any, Callable, Optional, Protocol, Sequence

from pydantic import BaseModel, Field, model_validator

from .eg_books import EG_ORG_ID, IConnection

ROL_DATABASE = "nonprofit_finance"
UNCATEGORIZED = "Uncategorized"
UNCATEGORIZED_CLS = "cat-uncategorized"
UNCATEGORIZED_BG = "#BFBFBF"
UNCATEGORIZED_FG = "#000000"
VENDOR_KEY = r"^[a-z0-9][a-z0-9_]{0,79}$"

# Words a card statement puts in front of the merchant's name. They say how the
# money moved, not who was paid, so they never start a vendor key.
_LEADING_NOISE = re.compile(
    r"^(?:(?:purchases and adjustments|payments and other credits|debit card purchase(?: at)?"
    r"|pos purchase|recurring payment|checkcard|purchase)\s+|(?-i:%s)\s+(?=\S+\s))+" % "|".join(
        "AL AK AZ AR CA CO CT DE FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ"
        " NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()),
    re.IGNORECASE)


class ICategoryNode(Protocol):
    id: int

    @property
    def label(self) -> str: ...


class IReportStyle(Protocol):
    background: str
    font: str
    css_class: str


class ITaxonomy(Protocol):
    def selectable_report_categories(self) -> Sequence[Any]: ...
    def report_category_for(self, category_id: Optional[int]) -> Any: ...
    def style_for(self, category_id: Optional[int]) -> Any: ...


class IVendorBook(Protocol):
    def resolve(self, description: str) -> Optional[str]: ...
    def save(self, vendor_key: str, category_id: int, raw_description: str) -> None: ...


class CategoryChoice(BaseModel):
    name: str
    category_id: Optional[int]
    cls: str
    bg: str
    fg: str


class SetCategoryRequest(BaseModel):
    org_id: int = Field(default=EG_ORG_ID, frozen=True)
    transaction_id: Optional[int] = Field(default=None, gt=0)
    expense_id: Optional[int] = Field(default=None, gt=0)
    reporting_category: str = Field(min_length=1, max_length=200)
    vendor_key: str = Field(default="", max_length=80)

    @model_validator(mode="after")
    def _names_one_row(self) -> "SetCategoryRequest":
        if (self.transaction_id is None) == (self.expense_id is None):
            raise ValueError("name one row: a transaction_id or an expense_id")
        return self


class SetCategoryResult(BaseModel):
    ok: bool
    transaction_id: Optional[int]
    category_id: Optional[int]
    category: str
    cls: str
    bg: str
    fg: str
    expense_id: Optional[int]
    expense_note: str
    vendor_key: str
    vendor_saved: bool
    vendor_note: str


def palette(taxonomy: ITaxonomy) -> list[CategoryChoice]:
    """The dialog's squares, in the taxonomy's display order, then Uncategorized."""
    choices = []
    for node in taxonomy.selectable_report_categories():
        style = taxonomy.style_for(node.id)
        choices.append(CategoryChoice(
            name=node.label, category_id=int(node.id), cls=style.css_class,
            bg=style.background, fg=style.font))
    choices.append(CategoryChoice(
        name=UNCATEGORIZED, category_id=None, cls=UNCATEGORIZED_CLS,
        bg=UNCATEGORIZED_BG, fg=UNCATEGORIZED_FG))
    return choices


def style_of(taxonomy: ITaxonomy, category_id: Optional[int]) -> CategoryChoice:
    """How a row filed under ``category_id`` is labelled and painted."""
    node = taxonomy.report_category_for(category_id)
    if node is None:
        return CategoryChoice(name=UNCATEGORIZED, category_id=None, cls=UNCATEGORIZED_CLS,
                              bg=UNCATEGORIZED_BG, fg=UNCATEGORIZED_FG)
    style = taxonomy.style_for(category_id)
    return CategoryChoice(name=node.label, category_id=int(node.id), cls=style.css_class,
                          bg=style.background, fg=style.font)


def suggest_vendor_key(description: str) -> str:
    """A first guess at a vendor key from a bank description: EG edits it.

    The merchant's first two words, before the store number: "PANERA BREAD
    203346 P TAMPA" gives ``panera_bread``, "RACETRAC377 00003772" ``racetrac``.
    """
    text = _LEADING_NOISE.sub("", (description or "").strip())
    words: list[str] = []
    for token in text.split():
        if words and (re.fullmatch(r"[\d#*\-./]+", token) or "#" in token):
            break
        if re.search(r"[A-Za-z]", token):
            token = re.sub(r"\d+$", "", token)
        word = re.sub(r"[^a-z0-9]+", "_", token.lower()).strip("_")
        if word:
            words.append(word)
        if len(words) == 2:
            break
    return "_".join(words)[:80]


def alias_regex(vendor_key: str) -> str:
    """A pattern that finds the vendor's words in a description, spaced or not."""
    return r"[\W_]*".join(re.escape(part) for part in vendor_key.split("_") if part)


class EgCategorizer:
    """EG's Set Category write, over an injected connection, taxonomy and vendor book."""

    def __init__(self, connect: Callable[[], IConnection], database: str, taxonomy: ITaxonomy,
                 vendor_book: IVendorBook, org_id: int = EG_ORG_ID):
        if not database or database == ROL_DATABASE:
            raise PermissionError("EG's categories are never written to the ROL books")
        self._connect = connect
        self._database = database
        self._taxonomy = taxonomy
        self._vendor_book = vendor_book
        self._org_id = org_id

    def _category_id_for(self, name: str) -> Optional[int]:
        if name == UNCATEGORIZED:
            return None
        for node in self._taxonomy.selectable_report_categories():
            if node.label == name:
                return int(node.id)
        raise ValueError(f"not one of EG's categories: {name}")

    def set_category(self, request: SetCategoryRequest) -> SetCategoryResult:
        if request.org_id != self._org_id:
            raise PermissionError("category write is for a different organization")
        vendor_key = request.vendor_key.strip()
        if vendor_key and not re.fullmatch(VENDOR_KEY, vendor_key):
            raise ValueError("a vendor key is lower-case letters, digits and underscores")
        category_id = self._category_id_for(request.reporting_category.strip())
        conn = self._connect()
        try:
            cur = conn.cursor()
            cur.execute("SELECT DATABASE() AS db")
            current = (cur.fetchall() or [{}])[0]
            current_db = current.get("db") if isinstance(current, dict) else current[0]
            if current_db != self._database:
                raise PermissionError(f"connected to {current_db}, not EG's books ({self._database})")
            cur.execute("START TRANSACTION")
            if request.transaction_id is not None:
                description, expense_id, expense_note = self._file_bank_row(
                    cur, request.transaction_id, category_id)
            else:
                description, expense_id, expense_note = self._file_expense(
                    cur, request.expense_id, category_id)
            conn.commit()
        except Exception:
            try:
                conn.rollback()
            finally:
                conn.close()
            raise
        conn.close()

        vendor_saved, vendor_note = False, ""
        if category_id is None:
            vendor_note = "Uncategorized: the vendor key file was left alone"
        elif not vendor_key:
            vendor_note = "no vendor key given, so none was saved"
        else:
            try:
                self._vendor_book.save(vendor_key, category_id, description)
                vendor_saved, vendor_note = True, f"{vendor_key} saved under this category"
            except Exception as exc:  # the category is committed; say the yaml wasn't
                vendor_note = f"category saved, but the vendor key was not: {exc}"
        style = style_of(self._taxonomy, category_id)
        return SetCategoryResult(
            ok=True, transaction_id=request.transaction_id, category_id=category_id,
            category=style.name, cls=style.cls, bg=style.bg, fg=style.fg,
            expense_id=expense_id, expense_note=expense_note,
            vendor_key=vendor_key, vendor_saved=vendor_saved, vendor_note=vendor_note)

    def _file_bank_row(self, cur: Any, transaction_id: int,
                       category_id: Optional[int]) -> tuple[str, Optional[int], str]:
        cur.execute(
            "SELECT id, transaction_date, amount, description FROM transactions"
            " WHERE id = %s AND org_id = %s FOR UPDATE",
            (transaction_id, self._org_id))
        rows = list(cur.fetchall() or [])
        if not rows:
            raise LookupError(f"no bank row {transaction_id} in EG's books")
        cur.execute("UPDATE transactions SET category_id = %s WHERE id = %s AND org_id = %s",
                    (category_id, transaction_id, self._org_id))
        expense_id, note = self._update_expense(cur, rows[0], category_id)
        return str(rows[0].get("description") or ""), expense_id, note

    def _file_expense(self, cur: Any, expense_id: int,
                      category_id: Optional[int]) -> tuple[str, Optional[int], str]:
        """A statement debit kept only as an expense: that one row, by its own id."""
        cur.execute(
            "SELECT id, description FROM expenses WHERE id = %s AND org_id = %s"
            " AND COALESCE(expense_role, '') NOT IN ('PARENT', 'LINE_ITEM') FOR UPDATE",
            (expense_id, self._org_id))
        rows = list(cur.fetchall() or [])
        if not rows:
            raise LookupError(f"no expense {expense_id} in EG's books")
        cur.execute("UPDATE expenses SET category_id = %s WHERE id = %s AND org_id = %s",
                    (category_id, expense_id, self._org_id))
        return str(rows[0].get("description") or ""), expense_id, f"expense {expense_id} filed"

    def _update_expense(self, cur: Any, txn: dict, category_id: Optional[int]) -> tuple[Optional[int], str]:
        amount = abs(Decimal(str(txn.get("amount") or 0)))
        cur.execute(
            "SELECT id, description FROM expenses WHERE org_id = %s AND expense_date = %s AND amount = %s"
            " AND COALESCE(expense_role, '') NOT IN ('PARENT', 'LINE_ITEM') FOR UPDATE",
            (self._org_id, txn.get("transaction_date"), amount))
        candidates = list(cur.fetchall() or [])
        if len(candidates) > 1:
            same = [c for c in candidates
                    if str(c.get("description") or "").strip() == str(txn.get("description") or "").strip()]
            candidates = same
        if len(candidates) != 1:
            why = "no expense" if not candidates else f"{len(candidates)} expenses"
            return None, f"{why} matched this bank row by date, amount and description; none was changed"
        expense_id = int(candidates[0]["id"])
        cur.execute("UPDATE expenses SET category_id = %s WHERE id = %s AND org_id = %s",
                    (category_id, expense_id, self._org_id))
        return expense_id, f"expense {expense_id} filed the same way"
