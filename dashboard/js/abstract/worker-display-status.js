// What a task is shown as: its ledger status group, or "stalled" when the ADW
// supervisor has recorded no progress for long enough to recommend action.
import { statusGroup } from "./bridge-workflow-render.js";

const STALLED_TIERS = ["recommend", "diagnose", "incident"];

/** Ids the supervisor currently reports as not progressing; none when its own heartbeat is stale. */
export function stalledIds(payload) {
  const state = payload?.escalation;
  if (!state?.available || state.stale || !Array.isArray(state.alerts))
    return new Set();
  return new Set(
    state.alerts
      .filter((alert) => STALLED_TIERS.includes(alert?.tier))
      .map((alert) => String(alert.task_id)),
  );
}

/** queued | running | stalled | completed | failed | cancelled | other */
export function displayStatus(task, stalled = new Set()) {
  const group = statusGroup(task?.status);
  const open = group === "queued" || group === "running";
  return open && stalled.has(String(task.id)) ? "stalled" : group;
}

/** The written label, so colour is never the only cue. */
export function displayLabel(task, group) {
  const status = task?.status ?? "unknown";
  return group === "stalled" ? `${status} (stalled)` : status;
}
