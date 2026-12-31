// agent-progress-render.js — pure HTML for the Agent Progress tab.
// Every value shown comes from /api/agent-progress; a missing one is said to be
// missing ("unknown"), never drawn as zero or as a percentage.

import { escHtml as esc } from "./codex-sync-status.js";

export const SUMMARY_FIELDS = [
  ["registered", "Registered agents"],
  ["available", "Available"],
  ["ready", "Ready on request"],
  ["running", "Running"],
  ["idle", "Idle"],
  ["queued_tasks", "Queued tasks"],
  ["blocked_requests", "Blocked requests"],
  ["open_requests", "Open requests"],
  ["stalled_tasks", "Stalled tasks"],
  ["restricted", "Reserved for Dad"],
  ["offline_or_unknown", "Offline or unknown"],
  ["active_alerts", "Active alerts"],
  ["failed_tasks_7d", "Failed tasks (7 days)"],
];

export function ageText(seconds) {
  if (typeof seconds !== "number" || !Number.isFinite(seconds))
    return "unknown";
  const s = Math.max(0, Math.round(seconds));
  if (s < 60) return `${s}s`;
  if (s < 3600) return `${Math.floor(s / 60)}m ${s % 60}s`;
  if (s < 86400)
    return `${Math.floor(s / 3600)}h ${Math.floor((s % 3600) / 60)}m`;
  return `${Math.floor(s / 86400)}d ${Math.floor((s % 86400) / 3600)}h`;
}

export function clockText(epoch, { millis = false } = {}) {
  if (typeof epoch !== "number") return "unknown";
  const d = new Date(epoch * 1000);
  const two = (n) => String(n).padStart(2, "0");
  const time = `${two(d.getHours())}:${two(d.getMinutes())}:${two(d.getSeconds())}`;
  const day = `${two(d.getMonth() + 1)}-${two(d.getDate())}`;
  return millis
    ? `${day} ${time}.${String(d.getMilliseconds()).padStart(3, "0")}`
    : `${day} ${time}`;
}

export function renderSummary(summary = {}) {
  return SUMMARY_FIELDS.map(([key, label]) => {
    const value = summary[key];
    const shown = typeof value === "number" ? value : "unknown";
    return `<div class="ap-count" data-count="${key}"><strong>${esc(shown)}</strong><span>${esc(label)}</span></div>`;
  }).join("");
}

export function renderSources(board) {
  const now = board.generated_at;
  const bad = (board.sources || []).filter((s) => s.stale || s.error);
  const head = `Last refresh ${clockText(now)}.`;
  if (!bad.length) return `<p>${esc(head)} All sources answered.</p>`;
  const items = bad
    .map((s) => {
      const since = s.fetched_at
        ? `last good ${ageText(now - s.fetched_at)} ago`
        : "no data";
      return `<li><strong>${esc(s.name)}</strong>: ${esc(s.error || "stale")} (${esc(since)})</li>`;
    })
    .join("");
  return `<p class="ap-stale">${esc(head)} Some information is stale or unavailable:</p><ul class="ap-stale">${items}</ul>`;
}

function workingText(card) {
  if (card.awake === true) return "working now";
  return card.awake === false ? "not working now" : "work not reported";
}

export function renderHeader(card) {
  const work = card.supervisor
    ? workingText(card)
    : card.running.length
      ? `${card.running.length} running`
      : card.queued.length
        ? `${card.queued.length} queued`
        : "no assignment";
  const flags = [
    card.blocker_count ? `${card.blocker_count} blocked request(s)` : "",
    card.history?.[0]?.state === "failed" ? "last task failed" : "",
  ].filter(Boolean);
  return `<span class="ap-status ap-${esc(card.color)}">${esc(card.status.toUpperCase())}</span>
<span class="ap-name">${esc(card.display_name)}</span>
<span class="ap-machine">${esc(card.machine_label)}</span>
<span class="ap-work">${esc(work)}</span>
${flags.map((f) => `<span class="ap-flag">${esc(f)}</span>`).join("")}`;
}

function progressBar(task) {
  const list = task.request?.checklist;
  if (list?.total) {
    return `<p class="ap-progress">Request checklist: ${esc(list.met)} of ${esc(list.total)} items proven
<progress max="${esc(list.total)}" value="${esc(list.met)}"></progress></p>`;
  }
  if (task.state !== "running") return "";
  return `<p class="ap-progress">This task has no measurable percentage <progress></progress></p>`;
}

function renderTask(task, now) {
  const started = task.started_at ? clockText(task.started_at) : "not started";
  const elapsed =
    task.elapsed_seconds == null
      ? ""
      : ` · running ${ageText(task.elapsed_seconds)}`;
  const progressed = task.last_progress_at
    ? `${ageText(now - task.last_progress_at)} ago`
    : "none recorded";
  const request = task.request
    ? `<p>Request <code>${esc(task.request.request_id)}</code> — ${esc(task.request.title)}</p>`
    : "<p>Not linked to a request.</p>";
  return `<div class="ap-task">
<p><strong>${esc(task.state)}</strong> · ${esc(task.operation)} in ${esc(task.workspace)} · <code>${esc(task.task_id)}</code></p>
${request}
<p>Started ${esc(started)}${esc(elapsed)} · attempt ${esc(task.attempts)}</p>
<p>Current step: ${esc(task.current_step || "none reported")}</p>
<p>Last task progress: ${esc(progressed)}${task.stall_tier && task.stall_tier !== "ok" ? ` · supervisor tier: <strong>${esc(task.stall_tier)}</strong>` : ""}</p>
${progressBar(task)}
<p class="ap-ids">ADW: ${esc(task.adw_ids.join(", ") || "none recorded")} · n8n execution: not reported by these sources</p>
</div>`;
}

function renderBlocker(b) {
  return `<li><code>${esc(b.request_id)}</code> ${esc(b.title)}<br>
Blocked on: ${esc(b.blocked_on || "no reason recorded")}<br>
Owner: <strong>${esc(b.blocked_owner || "not named")}</strong> · no progress for ${esc(b.since_progress || "unknown")}
${b.next_action ? `<br>Next: ${esc(b.next_action)}` : ""}
· recovery attempts: ${esc(b.recovery_attempts)}</li>`;
}

function renderHistory(item) {
  const why = item.error
    ? `<br><span class="ap-error">${esc(item.error_class ? `${item.error_class}: ` : "")}${esc(item.error)}</span>`
    : "";
  return `<li><strong>${esc(item.state)}</strong> ${esc(clockText(item.at))} <code>${esc(item.task_id)}</code>${item.adw_ids.length ? ` · ADW ${esc(item.adw_ids.join(", "))}` : ""}${why}</li>`;
}

function renderSupervisor(card, now) {
  const read = card.heartbeat_at
    ? `${ageText(now - card.heartbeat_at)} ago`
    : "unknown";
  return `<p>${esc(card.why)}</p>
<p>${esc(card.role)}</p>
<p>Work: ${esc(workingText(card))} · Todos waiting to start: ${esc(card.queued_todos ?? "unknown")}</p>
<p>Status last read: ${esc(read)} · Source: ${esc(card.source)}</p>`;
}

export function renderBody(card, now) {
  if (card.supervisor) return renderSupervisor(card, now);
  const beat = card.heartbeat_at
    ? `${ageText(now - card.heartbeat_at)} ago`
    : "never seen";
  const tasks = [...card.running, ...card.queued];
  return `<p>${esc(card.why)}</p>
<p>${esc(card.role || "No role recorded.")}</p>
<p>Runtime: ${esc(card.model || "not verified")} · Worker on ${esc(card.machine_label)} last checked in: ${esc(beat)}</p>
<h4>Current and queued work</h4>
${tasks.map((t) => renderTask(t, now)).join("") || "<p>Nothing assigned.</p>"}
<details data-key="blockers"><summary>Blocked requests (${esc(card.blocker_count)})</summary>
<ul>${card.blockers.map(renderBlocker).join("") || "<li>None.</li>"}</ul></details>
<details data-key="history"><summary>Recent tasks (${esc(card.history.length)})</summary>
<ul>${card.history.map(renderHistory).join("") || "<li>None in the records read.</li>"}</ul></details>`;
}

export function consoleText(lines) {
  return lines
    .map(
      (l) =>
        `${clockText(l.at, { millis: true })}  ${l.task_id}  [${l.phase}]  ${l.message}`,
    )
    .join("\n");
}

export function renderAssignForm(card) {
  if (card.assign_refusal) {
    return `<p class="ap-refusal">${esc(card.assign_refusal)}</p>`;
  }
  const options = (values) =>
    values.map((v) => `<option value="${esc(v)}">${esc(v)}</option>`).join("");
  return `<form class="ap-assign">
<label>Title <input name="title" required maxlength="200"></label>
<label>Instructions <textarea name="instructions" required maxlength="12000" rows="4"></textarea></label>
<label>Operation <select name="operation">${options([...card.operations].sort((a, b) => (a === "implement") - (b === "implement")))}</select></label>
<label>Workspace <select name="workspace">${options(card.workspaces)}</select></label>
<label>Related request (optional) <input name="request_id" pattern="rq_[0-9a-f]{24}" placeholder="rq_…"></label>
<p class="ap-note">A related request is named in the instructions. It is not added to that request's ledger, because the dashboard does not own it.</p>
<button type="submit">Assign</button>
<output name="result"></output>
</form>`;
}

export function renderOtherBlocked(rows) {
  if (!rows) return "<p>Unknown: requests could not be read.</p>";
  if (!rows.length) return "<p>None.</p>";
  return `<ul>${rows.map(renderBlocker).join("")}</ul>`;
}

export function renderAssignments(rows = []) {
  if (!rows.length) return "<p>Nothing has been assigned from this tab.</p>";
  return `<ul>${rows
    .map(
      (r) =>
        `<li><strong>${esc(r.state)}</strong> · ${esc(r.agent)} · ${esc(r.title)} · <code>${esc(r.task_id)}</code> · sent ${esc(clockText(r.submitted_at))}</li>`,
    )
    .join("")}</ul>`;
}

export function cardMatches(
  card,
  { machine = "", status = "", text = "" } = {},
) {
  if (machine && card.machine_label !== machine) return false;
  if (status === "attention") {
    if (!card.attention) return false;
  } else if (status && card.status !== status) return false;
  if (!text) return true;
  const haystack = [
    card.name,
    card.display_name,
    ...[...card.running, ...card.queued].flatMap((t) => [
      t.task_id,
      t.request?.request_id,
      t.request?.title,
      t.current_step,
    ]),
    ...card.blockers.flatMap((b) => [b.request_id, b.title]),
  ]
    .join(" ")
    .toLowerCase();
  return haystack.includes(text.toLowerCase());
}
