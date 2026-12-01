"""The Recently Stored page: every expense a Recent Transactions run stored, for a human to verify.

adw_interface_recent_transactions.py (agent_blocks) records the ids it stored in `recently_stored.json`
beside the pages in the ADW Generated folder. This page shows those expenses laid out exactly like the
Verified Transactions card of a 2025 statement verification report (e.g. Bank 6285 PDF 1): the same
stylesheet, the same three columns (Description | Signed Amount | Date), the same row markup. server.py
then runs it through the same human-verified hydration and category picker it applies to every report.html,
so clicking a row works here exactly as it does there.
"""

from __future__ import annotations

import html as _html
import json
import os
from decimal import Decimal, InvalidOperation
from typing import Callable

LEDGER_NAME = 'recently_stored.json'
TITLE = 'Recently Stored -- verify each transaction'

# The 2025 statement verification report's stylesheet, verbatim (the picker's own CSS is added by
# add_category_picker, exactly as for a report.html).
REPORT_CSS = """
    :root { --bg:#f6f8fb; --card:#fff; --ink:#1f2937; --muted:#6b7280;
      --line:#d9e1ec; --header:#0f172a; --success:#15803d;
      --success-bg:#dcfce7; --warning:#b45309; --warning-bg:#fff7ed;
      --code-bg:#0b1020; --code-ink:#dbeafe; --shadow:0 10px 30px rgba(15,23,42,.08); }
    * { box-sizing:border-box; }
    body { margin:0; font-family:Arial,Helvetica,sans-serif; background:var(--bg);
      color:var(--ink); line-height:1.5; }
    .page { max-width:1180px; margin:0 auto; padding:32px 18px 56px; }
    .card { background:var(--card); border:1px solid var(--line); border-radius:18px;
      padding:24px; box-shadow:var(--shadow); margin-bottom:20px; }
    .card h2 { margin:0 0 14px; color:var(--header); font-size:1.35rem; }
    table { width:100%; border-collapse:collapse; overflow:hidden; border-radius:12px;
      font-size:.95rem; }
    th,td { border-bottom:1px solid var(--line); padding:11px 12px; text-align:left;
      vertical-align:top; }
    th { background:#eef4ff; color:#172554; font-weight:700; }
    tr:last-child td { border-bottom:none; }
    .number { text-align:right; white-space:nowrap; }
    .center { text-align:center; white-space:nowrap; }
    .muted { color:var(--muted); }
    @media print { body { background:#fff; } .page { padding:0; } .card { box-shadow:none; } }
    @media (max-width:820px) { .card { padding:18px; }
      table { display:block; overflow-x:auto; white-space:nowrap; } }
    .cat-church-facility{background:#B8CCE4} .cat-church-utilities{background:#95B3D7}
    .cat-ministry-and-worship{background:#DCE6F1} .cat-office-and-administration{background:#4F81BD;color:#fff}
    .cat-food-and-hospitality{background:#F4F199} .cat-gifts-and-love-offerings{background:#A9D18E}
    .cat-robert-benefits-and-medical{background:#CCC0DA} .cat-rosemary-benefits-and-medical{background:#F4B6C2}
    .cat-travel-and-vehicle{background:#F4B683} .cat-insurance-taxes-and-fees{background:#FCD5B4}
    .cat-housing{background:#DDD9C4} .cat-personal{background:#948A54;color:#fff}
    .cat-uncategorized{background:#BFBFBF}
    /* Verified Transactions: click a row for its Vendor Key */
    #verified-transactions tbody tr { cursor: pointer; }
    #verified-transactions tbody tr:hover { outline: 2px solid #2563eb; outline-offset: -2px; }
"""


def read_ledger(directory: str) -> list[dict]:
    """The recorded entries, newest last; empty when nothing was stored yet or the file is unreadable."""
    try:
        with open(os.path.join(directory, LEDGER_NAME), encoding='utf-8') as handle:
            entries = json.load(handle).get('entries') or []
    except (OSError, ValueError, AttributeError):
        return []
    return [e for e in entries if isinstance(e, dict) and str(e.get('id', '')).isdigit()]


def signed_amount(amount: str) -> str:
    """'401.49' -> '-$401.49', the report's way of writing an outflow."""
    try:
        value = abs(Decimal(str(amount).replace('$', '').replace(',', '')))
    except InvalidOperation:
        return str(amount)
    return f'-${value:,.2f}'


def _esc(value: object) -> str:
    return _html.escape(str(value if value is not None else ''), quote=True)


def row_html(row: dict) -> str:
    """One Verified Transactions row, in the report's markup."""
    signed = signed_amount(row.get('amount') or '')
    category = row.get('reporting_category') or 'Uncategorized'
    return (
        f'<tr data-expense-id="{_esc(row.get("id"))}" data-expense-role="STANDALONE" '
        f'data-parent-expense-id="" data-vendor-key="{_esc(row.get("vendor_key") or row.get("id_light"))}" '
        f'data-description="{_esc(row.get("description"))}" data-signed-amount="{_esc(signed)}" '
        f'data-date="{_esc(row.get("date"))}" title="Click row to open category picker" '
        f'onclick="openCategoryPicker(this)" class="{_esc(row.get("cat_class") or "cat-uncategorized")}" '
        f'data-category-id="{_esc(row.get("category_id") or "")}" data-category-name="{_esc(category)}" '
        f'data-reporting-category="{_esc(category)}">'
        f'<td>{_esc(row.get("description"))}</td><td>{_esc(signed)}</td><td>{_esc(row.get("date"))}</td></tr>')


def report_html(rows: list[dict]) -> str:
    """The whole page: one report card holding the Verified Transactions table."""
    body = ''.join(row_html(r) for r in rows) or (
        '<tr><td colspan="3" class="muted">No transaction has been stored by a Recent Transactions run yet.</td></tr>')
    return (
        '<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1.0">\n'
        f'<title>{_esc(TITLE)}</title>\n<style>{REPORT_CSS}  </style></head><body><main class="page">\n'
        '<section class="card"><h2>Verified Transactions</h2><p class="muted">'
        f'The {len(rows)} debits Cashy read from the bank and stored, oldest first. Click a row to '
        'recategorize it or mark it verified.</p><table id="verified-transactions"><thead><tr>'
        '<th>Description</th><th class="number">Signed Amount</th><th>Date</th></tr></thead><tbody>'
        f'{body}</tbody></table></section>\n</main>\n</body></html>\n')


def build_recently_stored_html(directory: str, fetch_rows: Callable[[list[int]], list[dict]],
                               finish: Callable[[str], str] = lambda page: page) -> str:
    """The page for every recorded id; `finish` adds the verified markers and the category picker."""
    ids = [int(e['id']) for e in read_ledger(directory)]
    rows = fetch_rows(ids) if ids else []
    return finish(report_html(rows))
