// Mounts the per-supervisor health panel at the top of "What We're Working On".
// Like the request ledger below it, it has no poll loop: it reads
// /api/supervisor-health when the tab opens and when Refresh is clicked.
// It adds its own container and styles, so dashboard.html stays as it is.

import { renderSupervisorHealth } from "../abstract/supervisor-health-render.js";

const URL = "/api/supervisor-health";

const STYLE = `
.sv-panel { margin: 12px 0 16px; padding: 10px 16px; border: 1px solid #c8d1dc; border-radius: 8px; background: #fafbfc; color: #111; }
.sv-panel h3 { margin: 4px 0 8px; }
.sv-list { list-style: none; padding: 0; margin: 0; }
.sv-row { margin: 8px 0; line-height: 1.45; }
.sv-reasons { margin: 2px 0 0 24px; font-size: 13px; }
.sv-chip { display: inline-block; min-width: 150px; margin-right: 8px; padding: 2px 8px; border-radius: 4px; font-weight: 600; text-align: center; }
.sv-green { background: #43a047; color: #fff; }
.sv-yellow { background: #f9a825; color: #000; }
.sv-yellow_blink { background: #ffd43b; color: #333; animation: tab-alert-blink 1s step-end infinite; }
.sv-red { background: #b42318; color: #fff; }
`;

export function mountSupervisorHealth({ doc = document, http, wok }) {
  const section = doc.getElementById?.("working-on");
  if (!section || !http) return null;
  if (!doc.getElementById("supervisor-health-style")) {
    const style = doc.createElement("style");
    style.id = "supervisor-health-style";
    style.textContent = STYLE;
    doc.head?.appendChild(style);
  }
  const host = doc.createElement("section");
  host.id = "supervisor-health";
  host.className = "sv-panel";
  host.innerHTML = `<h3>Machine supervisors</h3><div data-supervisor-health="body"><p class="am-dim">Checking&hellip;</p></div>`;
  const heading = section.querySelector?.("h2");
  section.insertBefore(
    host,
    heading?.nextSibling || section.firstChild || null,
  );

  const panel = {
    payload: null,
    inflight: null,
    render() {
      const body = host.querySelector?.('[data-supervisor-health="body"]');
      if (body) body.innerHTML = renderSupervisorHealth(this.payload);
    },
    refresh() {
      if (this.inflight) return this.inflight;
      this.inflight = (async () => {
        try {
          this.payload = await http.getJSON(URL);
        } catch (error) {
          this.payload = {
            available: false,
            reason: `Request failed: ${error.message}`,
          };
        }
        this.render();
      })().finally(() => {
        this.inflight = null;
      });
      return this.inflight;
    },
  };

  if (wok && typeof wok.refresh === "function") {
    const refresh = wok.refresh.bind(wok);
    wok.refresh = () => {
      void panel.refresh();
      return refresh();
    };
  }
  return panel;
}
