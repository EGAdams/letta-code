// Renders one row per machine supervisor for "What We're Working On", from
// /api/supervisor-health (monitoring/supervisor_health.py). The colour is the
// supervisor's own (agent_blocks machine_supervisor/health.py); this file only
// draws it. Pure functions: no DOM.
//
//   green         healthy, or the work is verified complete
//   yellow        working, waiting or recovering
//   yellow_blink  waiting on another agent
//   red           a failure or a blocker a person must look at (white text)
import { TextUtils } from "./text-utils.js";

const esc = TextUtils.esc;

export const SUPERVISOR_COLOURS = ["green", "yellow", "yellow_blink", "red"];

const WORDS = {
  green: "Healthy",
  yellow: "Working or recovering",
  yellow_blink: "Waiting on another agent",
  red: "Needs a person",
};

export function supervisorColour(row) {
  return SUPERVISOR_COLOURS.includes(row?.colour) ? row.colour : "red";
}

function when(seconds) {
  if (!seconds) return "";
  const d = new Date(seconds * 1000);
  return Number.isNaN(d.getTime()) ? "" : d.toLocaleTimeString();
}

function rowHtml(row) {
  const colour = supervisorColour(row);
  const reasons = (row.reasons || []).map((r) => `<li>${esc(r)}</li>`).join("");
  return `<li class="sv-row" data-supervisor="${esc(row.machine)}" data-colour="${colour}">
      <span class="sv-chip sv-${colour}">${esc(WORDS[colour])}</span>
      <strong>${esc(row.label || row.machine)}</strong>
      <span class="am-dim">${esc(row.line || "")}</span>
      ${reasons ? `<ul class="sv-reasons">${reasons}</ul>` : ""}
    </li>`;
}

export function renderSupervisorHealth(payload) {
  if (!payload || payload.available === false) {
    return `<p class="sv-unavailable"><span class="sv-chip sv-red">Unavailable</span> ${esc(payload?.reason || "Supervisor health could not be read.")}</p>`;
  }
  const rows = payload.machines || [];
  if (!rows.length)
    return `<p><span class="sv-chip sv-red">No supervisors</span> The status read named no machines.</p>`;
  const at = when(payload.fetched_at);
  return `<ul class="sv-list">${rows.map(rowHtml).join("")}</ul>
    <p class="am-dim">Checked ${esc(at || "just now")}${payload.refreshing ? " · a fresh check is running" : ""}.</p>`;
}
