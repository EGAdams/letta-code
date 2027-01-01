"""The Antigravity CLI (`agy`) quota: its extractor and its card.

Like the programs in extractors.py, the extractor runs on the machine being
measured. It reads the OAuth token `agy` keeps there and asks Google for the
quota summary. Google only answers that for `agy`'s own User-Agent. An expired
token is renewed by running `agy models`, which spends no quota.
"""

from __future__ import annotations

from model_stats.windows import UsageWindow, _human_reset

_ANTIGRAVITY_EXTRACT_PY = r'''
import datetime, json, os, subprocess, time, urllib.request, urllib.error
home = os.path.expanduser("~")
AG = os.path.join(home, ".gemini", "antigravity-cli")
URL = "https://daily-cloudcode-pa.googleapis.com/v1internal:retrieveUserQuotaSummary"
def _load():
    # Newer agy writes the "-unified" file; older ones the plain name.
    found = [os.path.join(AG, n) for n in
             ("antigravity-oauth-token-unified", "antigravity-oauth-token")]
    found = [p for p in found if os.path.exists(p)]
    if not found:
        return None
    with open(max(found, key=os.path.getmtime)) as fh:
        return json.load(fh)["token"]
def _expired(t):
    # "2027-01-01T16:17:46.278050627-05:00": drop the fraction, keep the zone.
    s = t.get("expiry") or ""
    if not s:
        return False
    zone = "+00:00" if s.endswith("Z") else s[-6:]
    when = datetime.datetime.fromisoformat(s[:19] + zone)
    return when.timestamp() < time.time() + 60
def _renew():
    agy = os.path.join(home, ".local", "bin", "agy")
    subprocess.run([agy if os.path.exists(agy) else "agy", "models"],
                   stdin=subprocess.DEVNULL, capture_output=True, timeout=30)
    return _load()
def _quota(t):
    req = urllib.request.Request(URL, data=b"{}", headers={
        "Authorization": "Bearer " + t["access_token"],
        "Content-Type": "application/json",
        "User-Agent": "antigravity/cli/1.6.7 linux/amd64"})
    return json.loads(urllib.request.urlopen(req, timeout=20).read().decode())
out = {"as_of": time.time()}
try:
    t = _load()
    if t is None:
        out["condition"] = "logged_out"
        out["error"] = "logged out (no agy token on this host)"
    else:
        if _expired(t):
            t = _renew()
        try:
            out["usage"] = _quota(t)
        except urllib.error.HTTPError as e:
            if e.code != 401:
                raise
            out["usage"] = _quota(_renew())
except urllib.error.HTTPError as e:
    out["error"] = "HTTP %d" % e.code
    out["condition"] = "rate_limited" if e.code == 429 else "unknown"
except Exception as e:
    out["error"] = str(e)[:140]
print(json.dumps(out))
'''

#: (row label, does this model id belong to it). First match wins. Code-named
#: models (carbon, neon...) say neither "pro" nor "flash", so they get their own
#: row rather than a guessed pool.
_POOLS = (
    ('Claude / GPT', lambda m: m.startswith(('claude', 'gpt'))),
    ('Gemini Pro', lambda m: '-pro' in m),
    ('Gemini Flash', lambda m: '-flash' in m),
    ('Gemini 4', lambda m: True),
)


def antigravity_windows(usage):
    """One row per pool, showing its most used model. Google reports, per model,
    whichever of the 5-hour and weekly caps is closest to being reached."""
    tightest = {}
    for group in usage.get('groups') or []:
        for bucket in group.get('buckets') or []:
            model = bucket.get('bucketId') or ''
            label = next(name for name, match in _POOLS if match(model))
            # Google's JSON drops zero values, so a bucket carrying only a
            # reset time is an exhausted one, not an unreported one.
            left = float(bucket.get('remainingFraction') or 0)
            if label not in tightest or left < tightest[label][0]:
                tightest[label] = (left, bucket.get('resetTime'))
    rows = []
    for label, _ in _POOLS:
        if label not in tightest:
            continue
        left, resets_at = tightest[label]
        row = UsageWindow(
            label=label,
            used_percent=round(100.0 * (1.0 - left), 1),
            resets_at=resets_at,
            resets_in=_human_reset(resets_at),
        ).to_payload()
        row['show_left'] = True   # the bar fills with what remains, not what's used
        rows.append(row)
    return rows
