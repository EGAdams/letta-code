# Agent Progress tab: evidence, 2026-12-28

Request `rq_3230956681c580ac646a724b`. Machine that serves the dashboard: DESKTOP-2OBSQMC.

## Why the earlier attempt was incomplete
`t_c2a2ac28dd2148413060669f` created only a diagnostic script and its test, then reported
IMPLEMENTED. The ledger marks d1 met on the task's success alone. No branch, worktree, patch
or live file held a tab.

## Code
Commits `ce6e12ca`, `30dc45b8`, `25242204` on main. Reused: Bridge `/agents`, `/requests`,
`/monitor/queue|watch|failures`, `/alerts`; the Worker Activity ledger reader; the ADW
supervisor's stall tiers; `POST /tasks`.

## Tests
- `pytest -q tests/test_agent_progress.py`: 44 passed.
- `bun test js/tests` in the deploy gate on SQMC: 3165 passed, 2 skipped, 0 failed.
- `pytest -q tests` on SQMC at `ce6e12ca` plus the field-type fix: 4426 passed, 4 failed,
  5 skipped. The same 4 fail at the base `2f6c199b` (three `srv.` ceiling tests in
  `test_http_app_ports.py`, one in `test_scan_jobs_wiring.py`). Not rerun after the review fixes.

## Independent review
A separate reviewer agent read `ce6e12ca` and then `30dc45b8`. It found private step text in
the console, redaction gaps, stale states shown as current, and wrong failure times; then
four smaller defects. All were fixed with tests except one judgement call: request titles
and blocker reasons stay visible for private agents, because the dashboard already shows them.
The last fix commit `25242204` was not re-reviewed.

## Deployment
- ADW `08dcc735`, release `20261228T055145-08dcc735`, health checks passed.
- Rollback: `uv run adws/adw_deploy.py deploy.rollback --project dashboard --release-id 20261228T055145-08dcc735`
- Uncommitted EG Finances files `category_taxonomy.py` and `finance/eg_books_service.py` were
  set aside for the restart, so the server runs their committed versions, as before. The
  first restore failed (wrong directory); they were restored right after and match their
  SHA-256 and the backup. A later restart would load the unfinished versions.
- Backup: `~/.local/share/agent_progress_release/before_20261228T055123/`
- The release record lists 44 files: it covers everything since the previous ADW release.
- URL: `https://desktop-2obsqmc.tailb8fc54.ts.net/dashboard.html` (port 8765 on SQMC).

## Live acceptance (headless Chromium on SQMC, not EG's own Chrome)
Screenshots and JSON: `/home/adamsl/letta-code-evidence/agent_progress_20261228/`
- A: tab renders 38 agents. B: Sheila on BATI, idle, worker seen; the old 39 h "running"
  record is not shown as running.
- C, D, G, H: assigned from the tab `t_30a7372c9b7f2867a0d2f601` (codex, inspect) and
  `t_4ee6bb94093268975ad5e0e0` (sheila, inspect). Both showed RUNNING at once, with console
  events, then succeeded. Answers: the six status names; `BATI`.
- E: 25 idle, 13 unknown. No offline agent existed to observe live.
- F: blocked requests show owner and reason on cards; 82 more are listed as waiting on people.
- I: open cards, console scroll and half-typed text survived refreshes.
- J: Dad's agents show "Reserved". Server-side refusals are covered by tests, not probed live.
- K: What We're Working On, Notes, Plan for Today, EG Finances opened; no page errors.
  Worker Activity was checked by API (200) only. Object Debugger was not opened.

## Gaps
- No n8n execution ids reach these sources. ADW `08dcc735` is in the deploy ledger and was not
  found in `adws/adw_data/object_trace.db`.
- A related request typed on the form is written into the instructions, not linked in the ledger.
- 13 agents are unknown: the dashboard's Bridge access does not list them.
- Worker Activity's sidebar still shows Sheila's `t_727fe0c11ccc45f1cf520457` as running
  although the Bridge finished it.

## Counts at 2026-12-28 05:57 EST
102 open, 102 blocked, 73 active alerts. No request was closed or created.
