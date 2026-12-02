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

function requestCard(r) {
  const next = r.blocked_on || r.next_action || "No next step recorded.";
  const deliverables = rows(r.deliverables)
    .map(
      (d) =>
        `<li>${esc(d.label || d.key)}: <strong>${esc(d.status || "unknown")}</strong>${d.evidence ? ` — ${esc(d.evidence)}` : ""}</li>`,
    )
    .join("");
  const tasks = rows(r.child_tasks)
    .map(
      (t) =>
        `<li>${esc(t.task_id)}: ${esc(t.agent || "")} ${esc(t.operation || "")} — ${esc(t.state || "unknown")}</li>`,
    )
    .join("");
  return `<details class="worker-request" data-request-id="${esc(r.request_id)}">
    <summary><strong>${esc(r.title || r.request_id)}</strong><span class="request-status">${esc(r.phase || "unknown")} · ${esc(age(r))} since progress</span></summary>
    <p><strong>Next step:</strong> ${esc(next)}</p>
    <p><strong>Responsible:</strong> ${esc(r.blocked_owner || r.responsible || "not recorded")}</p>
    ${r.progress_note ? `<p><strong>Latest progress:</strong> ${esc(r.progress_note)}</p>` : ""}
    ${deliverables ? `<p><strong>Deliverables</strong></p><ul>${deliverables}</ul>` : ""}
    <details><summary>Task history (${rows(r.child_tasks).length}) and request ID</summary><p>${esc(r.request_id)}</p><ul>${tasks}</ul></details>
  </details>`;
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
    ${open.map(requestCard).join("")}
    ${closed.length ? `<details><summary>Recently closed (${closed.length})</summary><ul>${closed.map((r) => `<li>${esc(r.title)} — ${esc(r.state)}${r.outcome ? `: ${esc(r.outcome)}` : ""}</li>`).join("")}</ul></details>` : ""}
  </section>`;
}
