"""The Recently Stored page: every expense a Recent Transactions run stored, for a human to verify.

adw_interface_recent_transactions.py (agent_blocks) records the ids it stored in `recently_stored.json`
beside the pages in the ADW Generated folder. This page shows those expenses through the same Verified
Transactions table, category picker and human-verified flag as Recent Report, so each row is checked, and
marked verified, in the one place a person already does that.
"""

from __future__ import annotations

import json
import os
from typing import Callable

LEDGER_NAME = 'recently_stored.json'
LABEL = 'Recently Stored -- verify each transaction'


def read_ledger(directory: str) -> list[dict]:
    """The recorded entries, newest last; empty when nothing was stored yet or the file is unreadable."""
    try:
        with open(os.path.join(directory, LEDGER_NAME), encoding='utf-8') as handle:
            entries = json.load(handle).get('entries') or []
    except (OSError, ValueError, AttributeError):
        return []
    return [e for e in entries if isinstance(e, dict) and str(e.get('id', '')).isdigit()]


def intake_for(entries: list[dict]) -> dict:
    """An intake record shaped for build_recent_intake_html: newest ids first."""
    ids = [int(e['id']) for e in reversed(entries)]
    return {
        'label': LABEL, 'layout': 'statement_report', 'status': 'complete', 'kind': 'statement', 'doc_kind': 'statement',
        'expense_ids': ids, 'duplicate_expense_ids': [], 'stored': len(ids), 'parsed': len(ids),
        'dispatched_at': max((e.get('stored_at') or 0 for e in entries), default=None) or None,
    }


def build_recently_stored_html(directory: str, build_intake_html: Callable[[dict], str]) -> str:
    entries = read_ledger(directory)
    if not entries:
        return ('<!doctype html><meta charset="utf-8"><body style="font-family:sans-serif;padding:2em">'
                '<h2>Recently Stored</h2><p>No transaction has been stored by a Recent Transactions run yet.</p>')
    return build_intake_html(intake_for(entries))
