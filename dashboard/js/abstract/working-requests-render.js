// Read-only projection of the existing gateway ledger. Compact summaries keep
// historical work reviewable without covering today's note or conversation.
import { TextUtils } from "./text-utils.js";

const esc = TextUtils.esc;
const rows = (value) =>
  (Array.isArray(value) ? value : []).filter((r) => r && typeof r === "object");

function age(request) {
  const seconds = request.since_progress_seconds;
  if (typeof seconds !== "number" || seconds < 86400)
    return request.since_progress || "unknown";
  const days = Math.floor(seconds / 86400);
  const hours = Math.floor((seconds % 86400) / 3600);
  return `${days} day${days === 1 ? "" : "s"} ${hours} hour${hours === 1 ? "" : "s"}`;
}

const isNewlyImported = (value) =>
  value?.newly_imported === true || value?.import_status === "new";
const isExplicitBlocker = (value) =>
  value?.phase === "blocked" || value?.blocked === true;

// Felicia's request is intentionally a display projection until the gateway
// exposes a writable subtask contract. Never use this catalogue to infer
// completion: matching gateway children win, and unmatched rows stay
// unverified.
const SHEILA_BREAKDOWN = [
  [
    "Sheila acceptance",
    [
      ["runtime-prompt", "Runtime prompt"],
      ["eg-1972-oauth", "EG-1972 OAuth"],
      ["lancedb-memory", "LanceDB cross-session memory"],
      ["adw-execution", "ADW execution"],
      ["post-office", "Post Office"],
      ["debugger", "Debugger"],
      ["live-bati-proof", "Live BATI proof"],
    ],
  ],
  ["Review commit", [["commit-934270b", "Review commit 934270b"]]],
  [
    "EG decisions",
    [
      ["accounts-books", "Accounts / books"],
      ["unattended-approval-limits", "Unattended approval limits"],
      ["host", "Host"],
    ],
  ],
  ["Bridge route", [["bridge-route", "Bridge route"]]],
  ["Worker lane", [["worker-lane", "Worker lane"]]],
  ["ADW delegation", [["adw-delegation", "ADW delegation"]]],
  ["Tests", [["tests", "Tests"]]],
  ["Deploy", [["deploy", "Deploy"]]],
  ["Acceptance", [["acceptance", "Acceptance"]]],
];

const SHEILA_REQUEST_ID = "rq_5d04903c58392c2608349fe6";
const SHEILA_COORDINATION = [
  "t_70871e8338db4ab4630ee1c5",
  "t_5fa59092062e1757723a008d",
  "t_b1eda7069e6531fba8fc6c1b",
];

function taskKey(task) {
  return String(task?.task_id || task?.id || task?.title || "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");
}

function renderSheilaBreakdown(r, tasks) {
  if (r.request_id !== SHEILA_REQUEST_ID) return "";
  const byKey = new Map(tasks.map((task) => [taskKey(task), task]));
  const rowsHtml = SHEILA_BREAKDOWN.map(([group, items]) => {
    const children = items
      .map(([id, label]) => {
        const actual = byKey.get(id) || byKey.get(taskKey({ title: label }));
        const state = actual?.state || actual?.phase || "unverified";
        const owner = actual?.agent || actual?.owner || "not recorded";
        const deps = actual?.dependencies || [];
        const checked = ["completed", "complete", "done", "succeeded"].includes(
          String(state).toLowerCase(),
        );
        return `<li class="request-breakdown-item is-${esc(state)}" data-subtask-id="${esc(`${SHEILA_REQUEST_ID}:${id}`)}"><label><input type="checkbox"${checked ? " checked" : ""} disabled aria-label="${esc(label)}"> ${esc(label)}</label><span class="request-breakdown-state">${esc(state)}</span><span class="request-breakdown-owner">Owner: ${esc(owner)}</span>${dependencyList(deps)}</li>`;
      })
      .join("");
    return `<details class="request-breakdown-group"><summary>${esc(group)}</summary><ul>${children}</ul></details>`;
  }).join("");
  return `<section class="request-breakdown" aria-label="Sheila request breakdown"><p><strong>Actionable breakdown</strong> — gateway state is authoritative; unmatched rows are unverified and read-only.</p>${rowsHtml}<p class="request-breakdown-coordination"><strong>Coordination dependencies:</strong> ${SHEILA_COORDINATION.map((id) => `<code>${id}</code>`).join(", ")}</p></section>`;
}

function dependencyList(value) {
  const dependencies = Array.isArray(value) ? value : [];
  if (!dependencies.length) return "";
  return `<p><strong>Dependencies</strong></p><ul class="request-dependencies">${dependencies
    .map(
      (dependency) =>
        `<li>${esc(typeof dependency === "object" ? dependency.label || dependency.id || dependency.name : dependency)}</li>`,
    )
    .join("")}</ul>`;
}

function stableId(prefix, parts) {
  return `${prefix}-${parts.map((part) => String(part ?? "unknown")).join("-")}`
    .toLowerCase()
    .replace(/[^a-z0-9_-]+/g, "-")
    .replace(/^-|-$/g, "");
}

function evidenceList(value) {
  const evidence = Array.isArray(value) ? value : value ? [value] : [];
  if (!evidence.length) return "";
  return `<p><strong>Acceptance evidence</strong></p><ul class="request-acceptance-evidence">${evidence
    .map(
      (item) =>
        `<li>${esc(typeof item === "object" ? item.label || item.description || item.url || item.id : item)}</li>`,
    )
    .join("")}</ul>`;
}

function taskAccordion(task, path = [0]) {
  const children = rows(
    task.children ||
      task.child_tasks ||
      task.substeps ||
      task.smaller_action_items ||
      task.action_items,
  );
  const label =
    task.title ||
    task.operation ||
    task.task_id ||
    `Task ${path[path.length - 1] + 1}`;
  const id = stableId(
    "request-task",
    path.concat(task.task_id || task.id || taskKey(task)),
  );
  const contentId = `${id}-content`;
  const details = [
    task.state || task.status || task.phase
      ? `<span class="request-task-state">${esc(task.state || task.status || task.phase)}</span>`
      : "",
    task.agent || task.owner
      ? `<p><strong>Owner:</strong> ${esc(task.agent || task.owner)}</p>`
      : "",
    task.description ? `<p>${esc(task.description)}</p>` : "",
    task.blocked_on
      ? `<p><strong>Blocked on:</strong> ${esc(task.blocked_on)}</p>`
      : "",
    dependencyList(task.dependencies),
    evidenceList(
      task.acceptance_evidence || task.acceptanceEvidence || task.evidence,
    ),
    children.length
      ? `<div class="request-task-children">${children.map((child, index) => taskAccordion(child, path.concat(index))).join("")}</div>`
      : "",
  ].join("");
  return `<details id="${id}" class="request-task"><summary aria-controls="${contentId}">${esc(label)}${details ? "" : ` — ${esc(task.state || "unknown")}`}</summary><div id="${contentId}">${details || `<p class="am-dim">No details recorded.</p>`}</div></details>`;
}

function requestCard(r) {
  const next = r.blocked_on || r.next_action || "No next step recorded.";
  const deliverables = rows(r.deliverables)
    .map(
      (d) =>
        `<li>${esc(d.label || d.key)}: <strong>${esc(d.status || "unknown")}</strong>${d.evidence ? ` — ${esc(d.evidence)}` : ""}</li>`,
    )
    .join("");
  const tasks = rows(r.child_tasks || r.tasks);
  const importedClass = isNewlyImported(r)
    ? " worker-request-newly-imported"
    : "";
  const activeClass =
    r.active === true || ["active", "running", "in_progress"].includes(r.phase)
      ? " notes-deed-review-active-line"
      : "";
  const blockerClass = isExplicitBlocker(r) ? " worker-request-blocker" : "";
  const priority = r.priority
    ? `<span class="request-priority">Priority: ${esc(r.priority)}</span>`
    : "";
  const blocker = isExplicitBlocker(r)
    ? `<span class="request-blocker-label">BLOCKED</span>`
    : "";
  const supervisor =
    r.supervisor_flag || r.recovery_action
      ? `<p><strong>Supervisor:</strong> ${esc(r.supervisor_flag || "Recovery required")}${r.recovery_action ? ` — ${esc(r.recovery_action)}` : ""}</p>`
      : "";
  return `<details class="worker-request${importedClass}${activeClass}${blockerClass}" data-request-id="${esc(r.request_id)}"${activeClass ? ' aria-current="true"' : ""}${blockerClass ? ' aria-label="Blocked request"' : ""}>
    <summary><strong>${esc(r.title || r.request_id)}</strong><span class="request-status">${esc(r.phase || "unknown")} · ${esc(age(r))} since progress ${priority} ${blocker}</span></summary>
    <p><strong>Next step:</strong> ${esc(next)}</p>
    <p><strong>Responsible:</strong> ${esc(r.blocked_owner || r.responsible || "not recorded")}</p>
    ${r.progress_note ? `<p><strong>Latest progress:</strong> ${esc(r.progress_note)}</p>` : ""}
    ${dependencyList(r.dependencies)}
    ${supervisor}
    ${deliverables ? `<p><strong>Deliverables</strong></p><ul>${deliverables}</ul>` : ""}
    ${renderSheilaBreakdown(r, tasks)}
    <details id="${stableId("request-history", [r.request_id])}"><summary>Task history (${tasks.length}) and request ID</summary><p>${esc(r.request_id)}</p>${tasks.length ? `<div class="request-task-list">${tasks.map((task, index) => taskAccordion(task, [r.request_id, index])).join("")}</div>` : "<p>No child tasks recorded.</p>"}</details>
  </details>`;
}

const OLD_SECONDS = 3 * 86400;
const isOld = (r) => r.since_progress_seconds >= OLD_SECONDS;
const UNDER_WAY = new Set(["running", "waiting", "recovering"]);

// Every open request lands in exactly one section, the first that takes it.
const SECTIONS = [
  { title: "Active", takes: (r) => UNDER_WAY.has(r.phase) },
  { title: "Older, no progress for 3 days", takes: isOld, folded: true },
  { title: "Blocked", takes: (r) => r.phase === "blocked" },
  { title: "Upcoming", takes: () => true },
];

function sections(open) {
  const groups = SECTIONS.map(() => []);
  for (const r of open) groups[SECTIONS.findIndex((s) => s.takes(r))].push(r);
  const order = [0, 2, 3, 1]; // the folded one is shown last
  return order
    .filter((i) => groups[i].length)
    .map((i) => {
      const heading = `${SECTIONS[i].title} (${groups[i].length})`;
      const cards = groups[i].map(requestCard).join("");
      return SECTIONS[i].folded
        ? `<details><summary>${heading}</summary>${cards}</details>`
        : `<h3>${heading}</h3>${cards}`;
    })
    .join("");
}

export function renderWorkingRequests(payload) {
  const state = payload?.requests;
  if (!state?.available)
    return `<p class="am-warn">${esc(state?.reason || "Request supervision unavailable.")} Requests are not known to be clear.</p>`;
  const open = rows(state.open);
  const phases = new Map();
  for (const r of open)
    phases.set(
      r.phase || "unknown",
      (phases.get(r.phase || "unknown") || 0) + 1,
    );
  const counts = [...phases].map(([phase, n]) => `${n} ${phase}`).join(" · ");
  const closed = rows(state.recently_closed);
  const watch = state.watch?.checked_seconds_ago;
  const freshness =
    typeof watch === "number"
      ? `Gateway checked ${watch} seconds ago.`
      : "Gateway watch freshness is unknown.";
  return `<section aria-label="Supervised requests"><p>${open.length ? `${open.length} open requests · ${esc(counts)}` : "No open requests on the gateway."}</p>
    <p class="am-dim">${esc(freshness)} Expand a request to review its next step and evidence. Blocked work is waiting; it is not executing.</p>
    ${sections(open)}
    ${closed.length ? `<details><summary>Completed and closed (${closed.length})</summary><ul>${closed.map((r) => `<li>${esc(r.title)} — ${esc(r.state)}${r.outcome ? `: ${esc(r.outcome)}` : ""}</li>`).join("")}</ul></details>` : ""}
  </section>`;
}
