"""The Antigravity CLI (`agy`) quota: its extractor and its card.

Like the programs in extractors.py, the extractor runs on the machine being
measured. It asks `agy` for its own `/usage` report, which spends no tokens and
leaves signing in and token renewal to `agy`. Do not call Google's quota
endpoint directly: it answered "100% left" while `/usage` showed real usage.
"""

from __future__ import annotations

from model_stats.windows import UsageWindow, _human_reset

_ANTIGRAVITY_EXTRACT_PY = r'''
import json, os, subprocess, time
agy = os.path.expanduser("~/.local/bin/agy")
out = {"as_of": time.time()}
try:
    r = subprocess.run(
        [agy if os.path.exists(agy) else "agy", "-p", "/usage",
         "--output-format", "json"],
        stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=45)
    try:
        out["usage"] = json.loads(r.stdout)["command"]["data"]
    except (ValueError, KeyError, TypeError):
        said = (r.stdout + r.stderr).strip()
        out["error"] = said[:140] or "agy printed nothing"
        if "sign in" in said.lower() or "not logged in" in said.lower():
            out["condition"] = "logged_out"
except Exception as e:
    out["error"] = str(e)[:140]
print(json.dumps(out))
'''

#: agy's bucket id -> row label. The 5-hour rows come first because the
#: rate-of-change bar measures the first row as a 5-hour window.
_ROWS = (
    ('gemini-5h', 'Gemini 5-hour'),
    ('gemini-weekly', 'Gemini weekly'),
    ('3p-5h', 'Claude / GPT 5-hour'),
    ('3p-weekly', 'Claude / GPT weekly'),
)


def antigravity_windows(usage):
    """agy reports what is left; the cards show what is used."""
    buckets = {b.get('id'): b
               for group in usage.get('groups') or []
               for b in group.get('buckets') or []}
    rows = []
    for bucket_id, label in _ROWS:
        bucket = buckets.get(bucket_id)
        if bucket is None:
            continue
        # Google's JSON drops zero values: no fraction means none is left.
        left = float(bucket.get('remaining_fraction') or 0)
        resets_at = bucket.get('reset_time')
        rows.append(UsageWindow(
            label=label,
            used_percent=round(100.0 * (1.0 - left), 1),
            resets_at=resets_at,
            resets_in=_human_reset(resets_at),
        ).to_payload())
    return rows
