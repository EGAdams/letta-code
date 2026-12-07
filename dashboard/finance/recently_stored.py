"""The Recently Stored page: every expense a Recent Transactions run stored, for a human to verify.

adw_interface_recent_transactions.py (agent_blocks) records the ids it stored in `recently_stored.json`
beside the pages in the ADW Generated folder. This page shows those expenses laid out exactly like the
Verified Transactions card of a 2025 statement verification report (e.g. Bank 6285 PDF 1): the same
stylesheet, the same three columns (Description | Signed Amount | Date), the same row markup. server.py
then runs it through the same human-verified hydration and category picker it applies to every report.html,
so clicking a row works here exactly as it does there.

A ledger entry may carry a `warning` (Mazda stored the row, but it looks like another expense -- e.g. two DTE
bills of $106.94 on one day, ACCT ...0544 and ...0020). That row gets a small yellow note in its upper-right
corner, like an Excel comment, and hovering it shows the text. It sits just left of the corner itself, which the
picker's blue scanned-statement triangle already uses.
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
    /* Only the newest import batch gets this marker; category colors remain unchanged elsewhere. */
    #verified-transactions tbody tr.new-import-batch td { background:#6b7280 !important; color:#fff !important; }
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
    /* A warning: an Excel-comment-like yellow note in the row's upper right; hover shows the comment. */
    #verified-transactions td.has-warning { position: relative; padding-right: 34px; }
    #verified-transactions .warning-note { position: absolute; top: 3px; right: 13px; width: 15px; height: 11px;
      background: #ffe94d; border: 1px solid #b8860b; box-shadow: 1px 1px 0 rgba(0,0,0,.25); }
    #verified-transactions .warning-text { display: none; position: absolute; top: 16px; right: 13px; z-index: 50;
      width: 300px; padding: 6px 8px; background: #ffffe1; color: #000; border: 1px solid #767676;
      box-shadow: 2px 2px 4px rgba(0,0,0,.3); font-size: .85rem; white-space: normal; text-align: left; }
    #verified-transactions td.has-warning:hover .warning-text { display: block; }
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


def warnings_by_id(directory: str) -> dict[int, str]:
    """The warning each recorded expense carries, if any."""
    return {int(e['id']): str(e['warning']) for e in read_ledger(directory) if e.get('warning')}


def row_html(row: dict, warning: str = '', new_import_batch: bool = False) -> str:
    """One Verified Transactions row, in the report's markup; a warning adds the yellow note to its last cell."""
    signed = signed_amount(row.get('amount') or '')
    category = row.get('reporting_category') or 'Uncategorized'
    return (
        f'<tr data-expense-id="{_esc(row.get("id"))}" data-expense-role="STANDALONE" '
        f'data-parent-expense-id="" data-vendor-key="{_esc(row.get("vendor_key") or row.get("id_light"))}" '
        f'data-description="{_esc(row.get("description"))}" data-signed-amount="{_esc(signed)}" '
        f'data-date="{_esc(row.get("date"))}" title="Click row to open category picker" '
        f'onclick="openCategoryPicker(this)" class="{_esc(row.get("cat_class") or "cat-uncategorized")}'
        f'{" new-import-batch" if new_import_batch else ""}" '
        f'data-category-id="{_esc(row.get("category_id") or "")}" data-category-name="{_esc(category)}" '
        f'data-reporting-category="{_esc(category)}">'
        f'<td>{_esc(row.get("description"))}</td><td>{_esc(signed)}</td>'
        + (f'<td class="has-warning" data-warning="{_esc(warning)}">{_esc(row.get("date"))}'
           f'<span class="warning-note" title="{_esc(warning)}" aria-label="Warning"></span>'
           f'<span class="warning-text">{_esc(warning)}</span></td></tr>'
           if warning else f'<td>{_esc(row.get("date"))}</td></tr>'))


def report_html(rows: list[dict], warnings: dict[int, str] | None = None,
                new_import_ids: set[int] | None = None) -> str:
    """The whole page: one report card holding the Verified Transactions table."""
    warnings = warnings or {}
    new_import_ids = new_import_ids or set()
    body = ''.join(row_html(r, warnings.get(int(r.get('id') or 0), ''),
                            int(r.get('id') or 0) in new_import_ids) for r in rows) or (
        '<tr><td colspan="3" class="muted">No transaction has been stored by a Recent Transactions run yet.</td></tr>')
    return (
        '<!DOCTYPE html>\n<html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1.0">\n'
        f'<title>{_esc(TITLE)}</title>\n<style>{REPORT_CSS}  </style></head><body><main class="page">\n'
        '<section class="card"><h2>Verified Transactions</h2><p class="muted">'
        f'The {len(rows)} debits Cashy read from the bank and stored, oldest first. Click a row to '
        'recategorize it or mark it verified. A yellow note in a row\'s corner is a warning: hover it to read why.</p><table id="verified-transactions"><thead><tr>'
        '<th>Description</th><th class="number">Signed Amount</th><th>Date</th></tr></thead><tbody>'
        f'{body}</tbody></table></section>\n</main>\n</body></html>\n')


def build_recently_stored_html(directory: str, fetch_rows: Callable[[list[int]], list[dict]],
                               finish: Callable[[str], str] = lambda page: page) -> str:
    """The page for every recorded id; `finish` adds the verified markers and the category picker."""
    entries = read_ledger(directory)
    ids = [int(e['id']) for e in entries]
    batch_ids = [str(e.get('import_batch_id') or e.get('batch_id') or '').strip()
                 for e in entries]
    latest_batch = next((batch for batch in reversed(batch_ids) if batch), '')
    new_import_ids = {int(e['id']) for e, batch in zip(entries, batch_ids)
                      if latest_batch and batch == latest_batch}
    rows = fetch_rows(ids) if ids else []
    return finish(report_html(rows, warnings_by_id(directory), new_import_ids))
