# Agent Progress tab: evidence, 2026-12-28

**The first part records the corrected version now live. Everything under "First release" is
the earlier state, kept as history; its gaps list is answered here.**

## Corrected version
| Part | Revision | Release |
|---|---|---|
| Dashboard corrections | `7d36ea1d` | `20261228T071324-075f640a` |
| Dashboard connection queue | `1aad690f` | `20261228T072725-6ca35bef` (live) |
| agent_blocks | `a10e51a` | `20261228T071108-0d00eefa` |
| Bridge gateway | `AlertWatch.php` `90b54523`, `FailureFeed.php` `b4480a8f`, `RequestWatch.php` `c13cd973` (SHA-256 starts) | backup `ownerref_20261228T060947` on the host |

## The questions
1. **Private titles.** Text belonging to another account is withheld on the server on every endpoint.
   EG's own requests that name a private agent are withheld on Agent Progress only. Live: 0 leaked
   words in 8 API responses, compared with 13 foreign requests (first page of 50 only), 10 foreign
   alerts and 6 foreign failures. Still open: local ledger rows from Dad's agents carry no owner, so
   Worker Activity can show them.
2. **13 unknown agents.** They are only in the post office list and have no standing worker. Own
   service: toyota, sydney, yolanda, cashy. On demand: opus, sonnet, mechanic, browser-recorder,
   statement-specialist, scala. Reserved for Dad: cashy-dad, dad-email, shiori. Live: 0 unknown of 38.
3. **Sheila's finished task.** Worker Activity read only the local ledger. Both views now share
   `monitoring/task_truth.py`. `t_727fe0c11ccc45f1cf520457` reads "ended".
4. **`08dcc735` absent.** The deploy script did not record itself in Object Trace then. It does now:
   `adw.run:075f640a` and `adw.run:6ca35bef`. `08dcc735` was not backfilled; its genuine
   record is `~/.local/share/adw_deploy/runs/08dcc735.json`.
5. **n8n.** Workflow `machSupMirrorSQMC`: execution 19172 is `075f640a`, 19213 is `6ca35bef`. Dry
   runs are not mirrored, by design. There is no execution for `08dcc735`.
6. **Review.** A separate reviewer: FAIL (7 findings, fixed), PASS (2 small ones fixed), PASS on
   `7d36ea1d` with `a10e51a`. It then passed the queue change as `e8b79d2e`; `1aad690f` differs
   only in the comment and commit message, reworded as it asked. It did not run the full suites or PHP.
7. **Chrome.** Checked in the debug Chrome on EG's desktop, in a background tab closed afterwards:
   38 cards, no script errors, no failed calls. EG's everyday Chrome has no debug port by design, so
   that check is still EG's to make.

`t_30a7372c9b7f2867a0d2f601` is not_found for ChatGPT because the dashboard's own connection
created it and it is linked to no request. The gateway hides other connections' tasks on purpose.
Routing and ledger are consistent; access was not changed.

## Deliverables of `rq_3230956681c580ac646a724b`
| | Asked | Evidence | Ledger |
|---|---|---|---|
| d1 | codex-writer implements | done by Claude Code in the commits above; the linked task made only a diagnostic script | met on task success alone |
| d2 | codex reviews | done by a separate Claude reviewer, not codex | nothing submitted |
| d3 | deploy | releases above | nothing submitted |
| d4 | machine-supervisor accepts | live checks above, not run by machine-supervisor | nothing submitted |

Only the connection that owns the request can submit d2 to d4. The request stays open.

## Tests
| Suite | Result |
|---|---|
| Dashboard Python, full, `7d36ea1d` | 4467 passed, 9 skipped, 9 failed; the same 9 fail on `3fc74f53` |
| Dashboard JS | 3163 passed, 2 skipped |
| Queue change: `test_http_app_*` and service management | 621 passed, 3 failed (among those 9) |
| agent_blocks | deployment 27, supervisor and mirror 307 (1 skip), object trace 39 passed |
| Gateway PHP, on a copy of the host's code | 253 passed |

## Connection queue
With a queue of 5, the host's `ListenOverflows` rose by 475 in one page load. With 128 it did not
move in two loads (60768), and the queue was seen as deep as 61. One earlier visit had 25 calls answer
502; the queue is a likely cause, not a proven one.

## Restart hazard
Uncommitted EG Finances work on SQMC needs `categories.org_id`, which the live database lacks. A
plain restart of `dashboard-server` loads that work and breaks EG Finances. Both releases set the
files aside and restored them with matching SHA-256. The categories answer is unchanged.

# First release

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
