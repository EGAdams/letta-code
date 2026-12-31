import { TextUtils } from "./text-utils.js";

const priorities = [
  ["Tax preparation", /\b(tax(es|ation)?|1040|990|1099|w-2)\b/i],
  ["Supervisor reliability", /\bsupervisor\b/i],
];

function brief(value) {
  const text = String(value).trim();
  return TextUtils.esc(text.length > 130 ? text.slice(0, 129) + "…" : text);
}

function snapshot(state, now) {
  const age = now - state.fetched_at;
  const checked = state.watch?.checked_seconds_ago;
  if (age > 300 || checked > 300)
    return "Stale snapshot (over five minutes old)";
  if (
    !Number.isFinite(age) ||
    age < 0 ||
    !Number.isFinite(checked) ||
    checked < 0
  )
    return "Snapshot age unverified";
  return (
    "Snapshot fetched " + new Date(state.fetched_at * 1000).toLocaleString()
  );
}

function update(row) {
  const owner = row.blocked_owner || row.responsible || "unknown";
  const progress = row.progress_note || row.phase || "unverified";
  const blocker = row.blocked_on || "none recorded";
  const stale = row.since_progress_seconds >= 86400 ? " · stale progress" : "";
  return `<p><strong>${brief(row.title || "Untitled request")}</strong> · Owner: ${brief(owner)}${stale}<br>
    Progress: ${brief(progress)} · Blocker: ${brief(blocker)}</p>`;
}

export function dailyBriefing(state, now = Date.now() / 1000) {
  const available = state?.available === true && Array.isArray(state.open);
  const rows = available ? state.open.filter(Boolean) : [];
  const decisions = rows.filter(
    (r) => /^eg$/i.test(String(r.blocked_owner).trim()) && r.blocked_on,
  );
  const items = decisions
    .slice(0, 3)
    .map(
      (r) => `<li>${brief(r.title || "Request")} — ${brief(r.blocked_on)}</li>`,
    );
  const status = available ? snapshot(state, now) : "Open requests unavailable";
  const empty = available
    ? "No blockers explicitly owned by EG in this snapshot."
    : "Unverified";
  const sections = priorities.map(([label, pattern]) => {
    const matches = rows.filter((r) => pattern.test(r.title));
    const row = matches.find((r) => r.blocked_on) || matches[0];
    return `<h4>${label}</h4>${row ? update(row) : "<p>Status unverified</p>"}`;
  });
  return `<p>${status} · Request reports are unverified.</p>
    <h3>Decisions for EG</h3>${items.length ? "<ol>" + items.join("") + "</ol>" : "<p>" + empty + "</p>"}
    <h3>Current priorities</h3>
    <p>One matching open request per priority, by title. Blockers shown first. See What We're Working On for details.</p>
    ${sections.join("")}`;
}
