/**
 * OpenRequestsChip -- a small marker, on every tab, for Star Trek Bridge
 * requests that are still stalled or blocked.
 *
 * "Got it" on an alert card hides the card for good, while the request it was
 * about stays open. This marker has no dismiss: it reads the Gateway's open
 * requests (relayed in /api/worker-activity) and goes away only when none needs
 * attention. It lives in navigation and opens the complete request ledger,
 * so historical blockers never cover the current workspace.
 */

const ATTENTION = new Set(["warning", "escalated"]);

export function summarizeRequests(payload) {
  const state = payload?.requests;
  if (!state?.available)
    return { label: "Bridge requests: status unknown", items: [] };
  const open = (Array.isArray(state.open) ? state.open : []).filter(
    (r) => r && ATTENTION.has(r.timer),
  );
  if (!open.length) return null;
  const phases = {};
  for (const r of open) phases[r.phase] = (phases[r.phase] || 0) + 1;
  const parts = Object.entries(phases).map(([phase, n]) => `${n} ${phase}`);
  const noun = open.length === 1 ? "request needs" : "requests need";
  return {
    label: `⚠ ${open.length} Bridge ${noun} attention · ${parts.join(" · ")}`,
    items: open.map((r) => ({
      title: String(r.title || r.request_id),
      line: `${r.phase}, ${r.since_progress || "?"} without progress`,
      next: String(r.next_action || r.blocked_on || ""),
    })),
  };
}

export class OpenRequestsChip {
  constructor({
    http,
    doc = globalThis.document,
    intervalMs = 60000,
    onSnapshot = () => {},
    onOpenRequests = () =>
      doc
        .querySelector?.('[data-nav="main"][data-target="working-on"]')
        ?.click(),
    setInterval: setIntervalFn = globalThis.setInterval?.bind(globalThis),
  } = {}) {
    if (!http) throw new Error("OpenRequestsChip requires an HttpClient");
    this._http = http;
    this._doc = doc;
    this._intervalMs = intervalMs;
    this._onSnapshot = onSnapshot;
    this._setInterval = setIntervalFn;
    this._onOpenRequests = onOpenRequests;
    this._box = null;
    this._button = null;
  }

  start() {
    this.poll();
    if (this._setInterval)
      this._setInterval(() => this.poll(), this._intervalMs);
  }

  async poll() {
    let payload;
    try {
      payload = await this._http.getJSON("/api/worker-activity");
    } catch {
      this._onSnapshot(null);
      return; // the dashboard itself is down; keep what was last shown
    }
    this._render(summarizeRequests(payload));
    this._onSnapshot(payload?.requests);
  }

  _render(summary) {
    if (!summary) {
      this._box?.remove();
      this._box = null;
      return;
    }
    if (!this._box) this._mount();
    const count = summary.items.length;
    this._button.textContent = count
      ? `${count} Bridge request${count === 1 ? "" : "s"} to review`
      : summary.label;
    this._button.setAttribute("aria-label", summary.label);
  }

  _mount() {
    const box = this._doc.createElement("div");
    box.id = "open-requests-chip";
    Object.assign(box.style, {
      marginTop: "12px",
      background: "#5a3d00",
      color: "#fff",
      borderRadius: "6px",
      boxShadow: "0 2px 8px rgba(0,0,0,.4)",
      fontSize: "13px",
      overflowWrap: "anywhere",
    });
    const button = this._doc.createElement("button");
    button.type = "button";
    button.setAttribute("aria-controls", "working-on");
    button.title = "Review all open Bridge requests";
    Object.assign(button.style, {
      display: "block",
      width: "100%",
      textAlign: "left",
      padding: "8px 12px",
      background: "transparent",
      color: "#fff",
      border: "none",
      cursor: "pointer",
      font: "inherit",
    });
    button.addEventListener("click", () => this._onOpenRequests());
    box.appendChild(button);
    (this._doc.getElementById?.("nav-main") || this._doc.body).appendChild(box);
    this._box = box;
    this._button = button;
  }
}
