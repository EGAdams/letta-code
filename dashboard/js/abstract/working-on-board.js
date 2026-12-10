// The reviewed priority board shown above the live request ledger on
// "What We're Working On". It is a snapshot: someone read every open gateway
// request against the repositories and the machines on `reviewed_at`, then
// sorted them. The ledger below it stays authoritative and live; when the two
// disagree, the ledger wins and this file is due for another review.
//
// To update: edit the items, move a request id between groups, bump
// `reviewed_at`. Every open request id should appear in exactly one item
// (the test checks there are no duplicates).

export const WORKING_ON_BOARD = {
  reviewed_at: "2026-12-10",
  reviewed_by:
    "Claude Code on Rosemary46 (supervisor reliability repair; keeps the 2026-12-08 interim review)",
  ledger_open_at_review: 61,
  groups: [
    {
      key: "broken",
      label: "Broken",
      title: "1. Still broken: fix these first",
      note: "Each of these makes other work unsafe or impossible. Work is live on a machine but in no commit, or the release gate is red.",
      items: [
        {
          title:
            "Supervisor reliability repair (2026-12-10): deploy and prove it live on all four machines",
          why: "Supervisors reported success they had not verified, a lost reply could queue a todo twice, an unreachable mailbox read the same as an empty one, and nothing restarted a supervisor's own units. The repair (agent_blocks machine_supervisor, gateway RequestWatch.php, the Level-3 machine-watchdog timer) is tested offline and live on R46; each machine is green, yellow, blinking yellow or red in the Machine supervisors panel above. 12 of the 54 blocked requests were blocked by these defects and need one re-check each once it is deployed, not a resubmit.",
          owner: "Claude Code on Rosemary46",
          requests: ["rq_3db6f3a751608072c1522069"],
          prompt_for: "ChatGPT, inside rq_3db6f3a75160",
          prompt: `Read agent_bridge/docs/SUPERVISOR_RELIABILITY_REPAIR_2026-12-10.md in agent_blocks. For each request it lists under "Blocked by a supervisor defect", read the request's current state and its child tasks, then record one request_update saying whether the original blocker is gone (with the task id or status read that proves it) or what still blocks it. Do not resubmit, close or mark any of them complete; EG closes requests.`,
        },
        {
          title:
            "Personal tax project 2020–2025: verify the plan milestones before any further filing work",
          why: "Highest financial and deadline risk in the supplied snapshot. rq_7abc720f9e23f09b1b745efa is blocked; no live evidence was available here to confirm which milestones are complete. Preserve existing records and verify milestones before requesting or uploading anything again.",
          owner:
            "EG / ChatGPT request owner for decisions; tax work agent only after the milestone check",
          requests: ["rq_7abc720f9e23f09b1b745efa"],
          prompt_for: "ChatGPT, inside rq_7abc720f9e23f09b1b745efa",
          prompt: `Read the current request and existing attachments/results first. Build a 2020–2025 milestone table from evidence already present: year, required item, evidence on hand, missing item, deadline, and next owner. Do not re-upload documents already present, take financial action, or close the request. If a milestone or deadline is unclear, ask EG one focused question and record it with request_update. Leave the request blocked until the exact blocker is cleared.`,
        },
        {
          title:
            "SQMC's live dashboard runs 14 uncommitted files (Plan for Today priorities, red blocker cards on this tab, Recently Stored)",
          why: "The dashboard is served from SQMC's working tree, so this code is live but in no commit. The deploy ADW would ship it unreviewed and restart the server, and there is nothing to roll back to. Every dashboard deploy waits on this.",
          owner: "Claude Code on SQMC",
          requests: ["rq_70ea51ab174e2da435026d47"],
          prompt_for:
            "Claude Code, run on SQMC (ssh adamsl@100.102.209.100), in ~/letta-code",
          prompt: `On SQMC, ~/letta-code has 14 uncommitted dashboard files that are already live (the dashboard is served from this working tree). They are Codex's work for gateway request rq_70ea51ab174e2da435026d47 (Plan for Today priority controls and nested accordions, red blocker cards and task accordions on What We're Working On) plus a Recently Stored change (finance/recently_stored.py) and a recent-transaction-review module. Nothing in them is reviewed.

1. Read every diff (git diff; git status for untracked). Delete dashboard/dashboard.html.orig if it is only a merge leftover; say so.
2. Split them into coherent commits by body of work (Plan for Today; What We're Working On; Recently Stored; recent-transaction review). Do not mix them.
3. Run ~/.bun/bin/bun test js/tests and the dashboard pytest suite. Five Python tests already fail on main (test_http_app_ports x3, test_pipecat_media groq, test_scan_jobs_wiring no_token); any other failure is yours to fix or to report.
4. Commit and push to origin/main. Then run the deploy ADW: adws/adw_deploy.py deploy.deploy --project dashboard, and check health.
5. Open the dashboard in a browser and confirm Plan for Today and What We're Working On both render without console errors.
Do not discard any of the work. If a part looks wrong, commit the rest and report that part with its diff.`,
        },
        {
          title:
            "Cashy's automatic Log In is live on R46 but uncommitted (7 files in ~/agent_blocks)",
          why: "R46 runs code that no other machine has and no commit holds. A pull or reset on R46 would lose it, and BATI, SQMC and Dad's computer are behind it.",
          owner: "Claude Code on R46 (Rosemary46)",
          requests: ["rq_253910f8ba89b89637b491a4"],
          prompt_for: "Claude Code, run on R46 (Rosemary46), in ~/agent_blocks",
          prompt: `On R46, ~/agent_blocks has uncommitted Cashy changes that are already live: adws/cashy/actions/account_actions.py, adws/cashy/actions/bank_actions.py, adws/cashy/tests/test_cashy_accounts.py, agent_bridge/docs/CASHY_R46.md, lancedb_memory/agent_bridge_worker/cashy_agent.py and its test. They make Cashy's "open bank" press Log In itself when Chrome has filled the form (real-mouse fallback, at most twice). This is the work for gateway request rq_253910f8ba89b89637b491a4.

1. Read the diff. Leave the catherine_agent_sdk submodule pointer out of the commit.
2. Run: cd adws && uv run --quiet --with pydantic --with pytest --with aiohttp --with lancedb --with pyarrow pytest -q cashy/tests, and the cashy agent tests in lancedb_memory/agent_bridge_worker/tests with lancedb_memory/.venv/bin/python -m pytest.
3. Commit with a message that says what was verified live and what was not (an automatic Log In on a signed-out session has not been seen yet). Push to origin/main.
4. Fast-forward SQMC (adw_deploy.py deploy.deploy --project agent_blocks), BATI (--project agent_blocks_bati, run on BATI) and Dad's computer (git merge --ff-only --autostash). Restart only the worker units whose code changed.
Do not sign in to the bank or press anything in Chrome.`,
        },
        {
          title:
            "Work done on Dad's computer and on BATI is in no commit (terminal service script, AppArmor audit, Dad Home edits, Sheila's memory)",
          why: "Requests are marked 'succeeded' but nobody can review or verify what changed. Dad's computer has adws/systemd/, adws/apparmor/, a PTY demo, Dad Home CSS/JS edits and ~/install-terminal-service.sh. BATI has Sheila's LanceDB memory (verified live 2026-12-02, never committed).",
          owner: "Claude Code on SQMC (SSH to Dad's computer and BATI)",
          requests: ["rq_b7018721", "rq_0c82fddf8be310c0f220db36"],
          prompt_for:
            "Claude Code, run on SQMC; Dad's computer via ssh adamsl@100.100.229.107, BATI via its own session",
          prompt: `Dad's computer (dadscomputer, reached from SQMC with ssh adamsl@100.100.229.107) has uncommitted work in ~/agent_blocks: modified HANDOFF.md, adws/dad_home/web/static/app.css and current-note.js; untracked adws/apparmor/, adws/dad_home/viewer_runtime/, adws/dad_pty_demo.py, adws/dad_pty_session.py, adws/systemd/. There is also ~/install-terminal-service.sh in the home directory. This is the output of gateway requests rq_b7018721... (consolidate terminal deployment into a home-directory shell script) and rq_0c82fddf8be310c0f220db36 (AppArmor/security audit). Separately, BATI holds Sheila's persistent memory code (agent_comms/executors/sheila_memory.py and five adw_sheila_memory_* ADWs), verified live 2026-12-02 and never committed.

For each machine:
1. Copy the changes to SQMC with scp/rsync (read-only on the source; do not edit or delete anything there) and read all of it. Never copy secrets or credentials.
2. Decide what belongs in the repository. Runtime state and per-machine files go to .gitignore, not into a commit.
3. Commit in coherent pieces on main, with their tests (cd adws && uv run --with pytest --with pydantic pytest -q dad_home/tests; Sheila's tests on BATI). Push.
4. Fast-forward each machine (git merge --ff-only --autostash on Dad's computer) and confirm git status is clean apart from the ignored files.
Report which request each commit answers. Dad's computer has no sudo for you; do not try.`,
        },
        {
          title:
            "The dashboard release gate is red: 5 Python tests fail on main",
          why: "run-deployment-gate.sh stops at pytest, so no dashboard release can pass its own gate. They fail the same way without any recent change: test_http_app_ports.py (3 Srv count tests), test_pipecat_media.py::test_groq_service_uses_fast_model_english_and_vocabulary_prompt, test_scan_jobs_wiring.py::test_no_token_and_browsers_are_refused.",
          owner: "Claude Code (any machine with ~/letta-code)",
          requests: [],
          prompt_for:
            "Claude Code, in ~/letta-code/dashboard (after the SQMC commit above is pushed)",
          prompt: `In ~/letta-code/dashboard, five Python tests fail on main and keep run-deployment-gate.sh red:
- tests/test_http_app_ports.py (three Srv count tests)
- tests/test_pipecat_media.py::test_groq_service_uses_fast_model_english_and_vocabulary_prompt
- tests/test_scan_jobs_wiring.py::test_no_token_and_browsers_are_refused
For each one, find out whether the code or the test is out of date (git log -S on the asserted value; read the commit that changed the behaviour). Fix the side that is wrong, and do not weaken an assertion just to make it pass. Then run the whole gate (./run-deployment-gate.sh, which includes the browser smoke test with DASHBOARD_BROWSER_SMOKE=1) until it is green. Commit, push, and report what each failure was.`,
        },
      ],
    },
    {
      key: "next",
      label: "Next",
      title: "2. Work next: agents can do these now",
      note: "In order. None of these waits on a decision from EG.",
      items: [
        {
          title:
            "Re-run the coding tasks that failed on the stale dev copy or on a usage limit",
          why: "Codex's Chase navigation (t_bb231c6e…) failed checks on the same stale agent_blocks_dev that broke finance-manager; 6f0fd87 fixed that and 8433961 now guards agents.json. The Post Office polling audit died on a weekly usage limit (since reset). Dad's Worker Q colours task was blocked on a question that is now answered.",
          owner:
            "ChatGPT (owns the requests) → codex-writer / claude-sonnet / dad-codex",
          requests: ["rq_27fb3054", "rq_523301b6", "rq_f8b5d727"],
          prompt_for:
            "ChatGPT (the conversation that owns these Bridge requests)",
          prompt: `Three Bridge requests failed for reasons that are now fixed. Re-submit each inside its own request (pass its request_id; do not open new requests):
1. rq_27fb3054 "Cashy: add Chase existing-account navigation": codex-writer implement failed checks because agent_blocks_dev was stale (fixed by commit 6f0fd87; agents.json is now guarded by 8433961). Submit the same brief again to codex-writer.
2. rq_523301b6 "Verify autonomous Post Office polling and heartbeat visibility": claude-sonnet inspect stopped on a weekly usage limit that has reset. Submit the same read-only audit again as an inspect.
3. rq_f8b5d727 "Dad's Worker Q: readable status colors and queue visibility": dad-codex stopped to ask whether the debugger fix was finished. It is (commit 82f81f75d, live). Submit the Worker Q styling task again with that answer in the brief, and ask for a regression test.
After each task ends, read its result, then request_update with what it proved, or request_close with the evidence.`,
        },
        {
          title:
            "Check the four fixes that shipped but were never seen working, then close their requests",
          why: "The code is live; only a look is missing. Pinned-lane queue coverage shipped in 3134ee7 and a3db58638. The Object Debugger supervisor logs are in main (a1dfe4b7). Dad's red failed segment shipped in 82f81f75d. Dad Home's picture gallery shipped in 43f61d8, after the 'returns JSON' report.",
          owner: "Claude Code on SQMC (browser check) → ChatGPT closes",
          requests: [
            "rq_b8de73e2",
            "rq_c59a849c",
            "rq_c5102b2b",
            "rq_cb83df6b",
          ],
          prompt_for: "Claude Code, run on SQMC",
          prompt: `Verify four already-shipped fixes in a real browser (Playwright with executable_path="/usr/bin/google-chrome" works on these machines) and report evidence for each. Change no code unless a check fails.
1. rq_b8de73e2 (ADW supervisor coverage): with commits 3134ee7 (gateway queue inventory across pinned lanes) and a3db58638 (ADW supervisor sees every lane) live, does the dashboard's ADW supervisor now report coverage_complete=true with every pinned lane listed? Quote the API answer.
2. rq_c59a849c (supervisor lifecycle and stalled-task logs in the Object Debugger): a1dfe4b7 is in main. Open the dashboard's Object Debugger and confirm supervisor lifecycle and ADW trace entries appear. Take a screenshot.
3. rq_c5102b2b (Dad's Object Debugger red failed segment): on Dad's computer (https://dadscomputer.tailb8fc54.ts.net/), select a historical failed run, confirm the segment is red and the click shows the failure detail, wait for a feed refresh, and confirm the selection stays.
4. rq_cb83df6b (Dad Home gallery returning JSON): 43f61d8 added the picture viewer and gallery. Open the gallery on Dad Home and confirm it shows the church_audio_equipment photos, not JSON. If the service is running older code, say so; do not restart it.
Write one line of evidence per request so ChatGPT can close it.`,
        },
        {
          title:
            "Bring Fifth Third's activity into the books while Cashy is signed in",
          why: "Cashy signed in to Fifth Third on R46 on 2026-12-06/07 (click_login t_7e240214…). The supplied snapshot still marks rq_c622369f and rq_82fe7068ec4883b708accb69 blocked, while rq_253910f8ba89b89637b491a4 is blocked. Verify signed-in state and capture/recovery evidence before filing; no financial action or password entry is authorized here. The snapshot-to-Scala handoff remains an implementation dependency.",
          owner:
            "ChatGPT drives cashy-r46; Claude Code builds the snapshot handoff",
          requests: ["rq_c622369f", "rq_82fe7068ec4883b708accb69"],
          prompt_for:
            "ChatGPT (cashy-r46), then Claude Code on SQMC for the handoff",
          prompt: `First read the current states of rq_c622369f, rq_82fe7068ec4883b708accb69, and rq_253910f8ba89b89637b491a4; this supplied list is partial, so do not infer that omitted Cashy requests are closed. Part A, for ChatGPT, inside request rq_c622369f: through Bridge agent cashy-r46 (machine R46, session r46-bridge), run status. If it is signed in, select_account for Essential Checking 5938 and then River of Life One 6285 (always name the account; 5938 is shared), and run recent_transactions for today. Hand rows to Mazda's statement store step only after capture is verified. If Cashy reports awaiting_user_login, stop and ask EG to sign in. Never type a password or make a financial change. Record evidence with request_update.

Part B, for Claude Code on SQMC, request rq_82fe7068ec4883b708accb69: add a snapshot-to-Scala handoff. Scala's storage (adws/adw_scala_storage.py, lancedb_memory/scala/storage/) copies by scanner scan id only. Add a second source, a Cashy snapshot file, behind the same interface: protected destination, no overwrite, SHA-256 checked after, a sidecar, and an audit line. EG has already authorised automatic filing after a verified capture. Write it test-first, run the scala and cashy suites, commit, deploy agent_blocks, and verify by filing one real snapshot and checking its hash on the destination.`,
        },
        {
          title:
            "Finish Sheila's last acceptance item, then her follow-up request",
          why: "rq_7e402704 is idle in the supplied snapshot and is a dependency for Felicia readiness. Sheila's 19/20 result is historical, not current acceptance evidence; finish the live BATI checks and supervisor/readiness proof before any Felicia clone or close.",
          owner: "Claude Code on SQMC (card) + ChatGPT (sheila agent)",
          requests: ["rq_b0bf4a3307995bb6ac4e1b92", "rq_7e402704"],
          prompt_for:
            "Claude Code on SQMC, after the uncommitted dashboard work is committed",
          prompt: `Sheila (Pi Coding Agent on BATI, Bridge agent sheila) passed 19/20 live acceptance tests on 2026-11-26. T19, a dashboard readiness card, is PARTIAL. Read ~/agent_blocks/agent_bridge/docs/SHEILA.md and SHEILA_ACCEPTANCE.json first.
1. Build the readiness card on the SQMC dashboard (~/letta-code/dashboard). It reads Sheila's {"sheila":"status"} answer through the existing bridge path and shows each acceptance test's result and its date. Write it test-first (bun tests), and do not touch unrelated dirty files.
2. Commit, push, deploy with adw_deploy.py deploy.deploy --project dashboard, and verify in a browser.
3. Then, for rq_7e402704 (Sheila live BATI acceptance before Felicia), run the inspect checks listed in the 2026-12-05 Plan for Today note under "Sheila acceptance → Felicia financial manager" (runtime prompt, EG-1972 OAuth, LanceDB cross-session memory, ADW, Post Office, debugger, live BATI) and report a pass or fail with evidence for each.`,
        },
        {
          title:
            "Finish enrolling Dad's computer: its Python dependencies are missing",
          why: "lancedb, pyarrow and claude_agent_sdk are missing from lancedb_memory/.venv there. Deliverable d3 (reboot recovery) has real evidence now: the reboot on 2026-11-28 at 18:20Z, task t_2159f0e7…, 6/6 checks.",
          owner: "dad-codex (via ChatGPT)",
          requests: ["rq_9687210f"],
          prompt_for: "ChatGPT → dad-codex, inside rq_9687210f",
          prompt: `Inside request rq_9687210f, ask dad-codex on dadscomputer to install the missing dependencies into ~/agent_blocks/lancedb_memory/.venv (lancedb, pyarrow, claude-agent-sdk; no sudo), then run lancedb_memory/tests/test_agent.py, test_lancedb_store.py and test_embedding_profiles.py with that venv and report the output. For deliverable d3, cite the real reboot evidence: the orderly reboot on 2026-11-28 at 18:20Z, after which the worker, the debugger feed and Dad Home all came back before login, and task t_2159f0e74ee704e89d3538ac succeeded 6/6. The earlier d3 evidence (t_8afa109d…) was wrong; replace it.`,
        },
        {
          title:
            "Prove two supervisors on a real event: 'Execute agent' on an alert, and failure mail",
          why: "Both are built and tested offline. 'Execute agent' (Sonnet) runs through BridgeRestRemediationRunner; 0a2abf28 lets a failed remediation be retried. Failure Triage is active on SQMC (failure-triage.timer). Neither has been seen end to end on a real incident.",
          owner: "Claude Code on SQMC",
          requests: ["rq_676da2d2", "rq_0a30b586"],
          prompt_for: "Claude Code, run on SQMC",
          prompt: `Two features are built but have never run end to end. Prove each one with one controlled, harmless incident and report the evidence.
1. rq_676da2d2: when the next real dashboard alert appears (or use a safe induced one, such as stopping and restarting a non-critical watched unit), press "Execute agent" with Sonnet and follow the run to completion. Record the task id, what the agent changed, and whether the alert cleared. Opus stays disabled.
2. rq_0a30b586: Failure Triage (adws/failure_triage, systemd user timer failure-triage on SQMC) mails EG through Yolanda when a cluster repeats or regresses. Confirm the timer is running, read clusters.json, and show one real mail it sent, with its date. If none has been sent, cause one with a deliberately failing test envelope, then remove it. Do not mail anyone except EG.`,
        },
      ],
    },
    {
      key: "eg",
      label: "Needs EG",
      title: "3. Waiting on EG: decisions or hands only EG can give",
      note: "Agents cannot move these. Each prompt is what to say to the agent once EG has decided.",
      items: [
        {
          title:
            "Finalize the deed of distribution and the affidavit of identity, then print each once",
          why: "Both are still DRAFT notes (L-4260, recording format, Liber 4 of Plats p. 31 unconfirmed). The print software is repaired and deployed. Never print a draft.",
          owner: "EG",
          requests: [
            "rq_e5da148e7687f3855bd2d93f",
            "rq_fab34f1d",
            "rq_10336fe5d287ed742ab19bb2",
          ],
          prompt_for: "ChatGPT, once EG says both are final",
          prompt: `EG has marked the deed of distribution and the affidavit of identity (511 Prince St SE) FINAL. Inside request rq_e5da148e7687f3855bd2d93f: attach each final PDF through Notes, stage it in the printer catalog (notes print, by catalog document_id), clear the blocker with request_update, and print each document exactly once on the HP OfficeJet 8120e. Then ask EG to confirm the paper came out; a finished spooler job is not proof. Close rq_fab34f1d and rq_10336fe5d287ed742ab19bb2 as superseded by this print, citing the task ids.`,
        },
        {
          title: "Review four supervisor branches waiting on SQMC",
          why: "The request supervisor wrote and offline-tested each change on its own branch under SQMC:~/supervisor_work/<request>/agent_blocks. None is merged. Some also need a fact from EG.",
          owner: "EG (review), then Claude Code merges",
          requests: [
            "rq_2830fa7978db0cc0fe92cb83",
            "rq_2e74c6bf91af92ad404b4e9e",
            "rq_3a043547",
            "rq_902fe2d167257d69c9f417f2",
          ],
          prompt_for:
            "Claude Code on SQMC, once EG has answered the questions in brackets",
          prompt: `Review and, where sound, merge the request supervisor's branches on SQMC. For each: cd ~/supervisor_work/<request>/agent_blocks, read the commit, rebase onto current origin/main, run its tests, and merge with a fast-forward only. Then deploy agent_blocks.
1. rq_2830fa79… commit cf9524c (NetworkProbe). Note that 15f573a on main already stops a network outage from waking supervisors, so merge only what it adds. [EG: each machine's router IP for the network check; the suppression and resume thresholds.]
2. rq_2e74c6bf… commit e0b4d3b (Scala creates nested cabinet folders on the fly). After deploying, run Scala's pending-copy retry to file the freezer and window scans. [EG: approve folder documents_511/solicitation, which rq_3a043547's filing was refused for.]
3. rq_902fe2d1… commit ce7f6e4 (Dad email contact aliases). Then set ~/.config/agent_blocks/yolanda_contacts.json on Dad's computer to only the approved aliases. [EG: the exact alias list.]
Report which were merged, which were not, and why.`,
        },
        {
          title: "R46 and BATI security and browser decisions",
          why: "Three decisions only EG can make: (a) keep the gateway on the shared host, which cannot hold WebSockets, or move it; (b) R46's passwordless sudo for /usr/bin/mysql is effectively root, so remove or narrow it; (c) to open chase.com on BATI, either widen bati-desktop's allowlist or fix BATI's WSL NAT (wsl --shutdown stops Docker/Letta and tailscaled).",
          owner: "EG",
          requests: ["rq_3aa1c46cf88e715611607d41"],
          prompt_for: "Claude Code, once EG has chosen",
          prompt: `EG has decided: [gateway host: keep / move to ___], [R46 mysql sudo: remove / narrow to ___], [Chase on BATI: add https://www.chase.com/ to bati-desktop's open allowlist / fix WSL NAT]. Carry out exactly those choices. For the allowlist, edit adws/bati_desktop policy and its tests (the 18 BatiPolicy tests must still pass, plus a new one for chase.com), deploy with --project agent_blocks_bati on BATI, and open chase.com through the bati_* tool. For sudo on R46, edit the sudoers drop-in with visudo -c validation and show the before and after. Record the result in rq_253910f8 and rq_3aa1c46c.`,
        },
        {
          title: "Things that need someone at Dad's computer",
          why: "The Bridge cannot start a foreground job on tty1, and there is no sudo without Dad's password. Both the terminal saver and the privileged AppArmor check need a person at the console.",
          owner: "EG or Dad, at the console",
          requests: ["rq_f333d8fd"],
          prompt_for: "Dad or EG, typed at Dad's computer's console",
          prompt: `At Dad's computer's physical console (tty1), log in and run:
  ~/install-terminal-service.sh   # or: ~/agent_blocks/adws/dad_home/terminal-saver.sh
  sudo aa-status | head -40
  sudo apt update
Then tell ChatGPT "done at the console" so it can record the result in rq_f333d8fd and rq_0c82fddf.`,
        },
        {
          title:
            "Dad's email: register the Dad Email agent and allow one live send test",
          why: "dad-codex stopped because the gateway maintainer must register Dad Email and EG must approve any live send.",
          owner: "EG",
          requests: ["rq_ad4ae3e8"],
          prompt_for: "Claude Code (gateway maintainer), once EG approves",
          prompt: `EG approves registering Bridge agent dad-email for Dad's church mailbox and one live send test to [EG's address only]. Register it in the gateway registry, protected (only chatgpt-bridge and toyota-bridge may submit), pin it to Dad's computer's machine lane, deploy the gateway files with a backup, and run one inbox read plus the one approved send. Record the task ids in rq_ad4ae3e8.`,
        },
        {
          title: "Felicia (finance clone of Sheila): EG's three decisions",
          why: "This is blocked on Sheila's acceptance (above) and on EG choosing the accounts or books, the unattended approval limits, and the host. Separately, deploying the finance-manager card (restored in SQMC's dev copy only) is EG's call.",
          owner: "EG",
          requests: ["rq_5d04903c58392c2608349fe6"],
          prompt_for: "ChatGPT, once EG has decided",
          prompt: `For Felicia (rq_5d04903c58392c2608349fe6), EG has decided: books = [___], unattended actions allowed up to [$___ / none], host = [BATI / SQMC]. Record these with request_update, then ask Claude Code on SQMC to review commit 934270b and the attempt in ~/supervisor_work/rq_5d04903c58392c2608349fe6, and to build the Bridge route, worker lane and ADW delegation test-first. Nothing deploys until Sheila's acceptance items are all green.`,
        },
      ],
    },
    {
      key: "close",
      label: "Close",
      title: "4. Already done, or overtaken: close these in the ledger",
      note: "The gateway lets only the requesting client close a request, so ChatGPT has to close these. Each line has the evidence to give as the reason.",
      items: [
        {
          title: "Close 18 requests that are finished or no longer needed",
          why: "These requests are 33% of the open list and hide the real blockers.",
          owner: "ChatGPT (request owner)",
          requests: [
            "rq_b3725e7967e0997c14b4f78b",
            "rq_7b79cbdd",
            "rq_4f92f1e8c6e08fd3221e28c4",
            "rq_3420f5f4",
            "rq_fc2755f6",
            "rq_7aa188e6",
            "rq_1adacc323fe81bd8fdcd320d",
            "rq_e7f95a093cc0deb6a74d886d",
            "rq_2efbd0b987493fa1bf234914",
            "rq_c77075fc",
            "rq_01c1a38a",
            "rq_76c42445",
            "rq_7f83c61c",
            "rq_68df10cbbd63728521b4fc4e",
            "rq_c2b79cc0",
            "rq_38c166d8",
            "rq_086db16a601efbddf76beb6f",
            "rq_8cc16be063ac15f4483a7014",
          ],
          prompt_for:
            "ChatGPT (the conversation that owns these Bridge requests)",
          prompt: `Please close these Bridge requests with request_close. Use "completed" where the gateway accepts it; otherwise use "cancelled" with the same reason. Read each request first, and skip any whose state has changed since 2026-12-07.
- rq_b3725e79 Diagnose dashboard errors: completed. Repair verified in Chrome 2026-11-30 (ADW f90f5aca); no uncaught errors, Notes and Terminal work.
- rq_7b79cbdd Live Dad–BATI Post Office test: completed. Live PASS 2026-11-29 00:09–00:10Z; Dad supervisor ADW 0c77e1dd replied RELAY-OK, and reply 20261129T000928Z_e427ba69 reached BATI.
- rq_4f92f1e8 DAD–SQMC Post Office routing: completed. Round trips verified both ways 2026-11-28 (POST_OFFICE_READINESS_2026-11-28.md), plus the relay test above.
- rq_3420f5f4 Sort Dad's church audio photos: completed. 2026-12-02: all 90 originals, verified ZIP, sorted into 8 equipment folders in ~/images/church_audio_equipment.
- rq_fc2755f6 Check Dad images folder: completed. Answered 2026-12-02 (0 images, 1 ZIP, 8 empty folders); "failed" only because it ran as implement, which ac87586 has since fixed.
- rq_7aa188e6 Verify Dad church inbox: completed. Mailbox reached; INBOX holds 0 messages.
- rq_1adacc32 Inspect Sheila architecture and memory: completed. Both inspect tasks succeeded (t_33641459…, t_2da56d48…); give EG their outputs in one message.
- rq_e7f95a09 and rq_2efbd0b9 (create and finish Sheila): completed, superseded by the live acceptance in rq_b0bf4a33 (19/20 PASS, 2026-11-26; close text in agent_bridge/docs/SHEILA.md).
- rq_c77075fc and rq_01c1a38a (open Fifth Third on R46): completed. Cashy signed in on R46, click_login t_7e240214992d3ff8a1ecf9fa (2026-12-06/07).
- rq_76c42445 (BATI Nov 20 plan) and rq_7f83c61c (Nov 21 goal): cancelled. Day plans long past; the scan filing continues in rq_2e74c6bf.
- rq_68df10cb and rq_c2b79cc0 (Dec 5 Plan for Today additions): read the 2026-12-05 plan note. If the Cashy recovery checklist is there, completed; if not, cancelled, with the open items carried into today's plan.
- rq_38c166d8 Refresh What We're Working On: completed. The reviewed priority board is live on the tab (2026-12-07).
- rq_086db16a Trace Dad's December 6 email: read dad-codex task t_01d6af2302e97968f11ab2f5's result, tell EG what it found, then completed.
- rq_8cc16be0 Supervisor follow-through for stalled printing: cancelled as a separate request. Its only open step is a real stalled print, which will happen with the deed print in rq_e5da148e.`,
        },
      ],
    },
    {
      key: "parked",
      label: "Parked",
      title: "5. Parked: large, and nothing to do until the work above moves",
      note: "Keep these open. Do not start them yet.",
      items: [
        {
          title:
            "Unify hands-free desktop and file operations on BATI, R46 and SQMC (with a Sydney training suite)",
          why: "This is large and depends on R46 and BATI being stable and committed (section 1). Sydney's pilot stopped at its 3-generation safety gate on 2026-11-16.",
          owner: "Multi-machine capability work",
          requests: ["rq_3a8ba52b"],
          prompt_for: "",
          prompt: "",
        },
        {
          title: "Machine supervisor as the second self-improvement pilot",
          why: "Waiting for a controlled baseline and an independent evaluation plan. No new generation or live activation without EG's approval.",
          owner: "Codex Writer / independent evaluator",
          requests: ["rq_57620055"],
          prompt_for: "",
          prompt: "",
        },
      ],
    },
  ],
  done_recently: [
    "2026-12-07: Worker Activity shows its workflow diagrams first again; the 49-row supervised requests table is folded (letta-code 980069065, live on SQMC).",
    "2026-12-07: This reviewed priority board, with a prompt for each area.",
    "2026-12-06/07: Cashy signed in to Fifth Third on R46 by herself (click_login t_7e240214…); her automatic Log In is live there but uncommitted.",
    "2026-12-05: A write task that makes an agent disappear from agents.json now fails (agent_blocks 8433961, live on SQMC).",
    "2026-12-05: R46 interop repair and hands-free Cashy: Allow pressed by voice, Log In with a real click (c711d39, pulled on SQMC, BATI and Dad's computer).",
    "2026-12-04: Coding agents start from current code (6f0fd87). This was the cause of several codex-writer failures.",
    "2026-12-04: Gateway queue inventory across pinned lanes (3134ee7); the ADW supervisor sees every lane (a3db58638).",
    "2026-12-04: A network outage no longer wakes the supervisors (15f573a); an answered read-only request counts as a success (ac87586).",
    "2026-12-04: Dad's home page: picture viewer, gallery and inventory (43f61d8); live debugger events (ad3cc2c).",
    "2026-12-02: 90 church audio photos verified and sorted into 8 equipment folders on Dad's computer.",
  ],
};
