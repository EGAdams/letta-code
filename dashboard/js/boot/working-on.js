// working-on.js — top-level "What We're Working On" tab.
//
// Reads the same gateway request ledger as System Status > Worker Activity
// (/api/worker-activity's `requests`: agent_blocks gateway/src/RequestWatch.php)
// through a compact read-only projection. Unlike Worker Activity it has no
// live poll loop: it fetches once when opened and
// again only when the user clicks Refresh.

import { renderWorkingRequests } from "../abstract/working-requests-render.js";

const URL = "/api/worker-activity";

export function createWorkingOn({ doc = document, http }) {
  const body = doc.getElementById("working-on-body");
  const WOK = {
    payload: null,
    inflight: null,
    render() {
      if (!body) return;
      const expanded = new Set(
        [...body.querySelectorAll("details[id][open]")].map(
          (element) => element.id,
        ),
      );
      body.innerHTML = renderWorkingRequests(this.payload);
      for (const id of expanded) {
        const element = [...body.querySelectorAll("details[id]")].find(
          (candidate) => candidate.id === id,
        );
        if (element) element.open = true;
      }
    },
    refresh() {
      if (this.inflight) return this.inflight;
      this.inflight = (async () => {
        try {
          this.payload = await http.getJSON(URL);
        } catch (error) {
          this.payload = {
            requests: {
              available: false,
              reason: `Request failed: ${error.message}`,
            },
          };
        }
        this.render();
      })().finally(() => {
        this.inflight = null;
      });
      return this.inflight;
    },
    open() {
      return this.refresh();
    },
  };

  body?.addEventListener("click", (event) => {
    if (event.target.closest?.("[data-working-on=refresh]")) void WOK.refresh();
  });

  return WOK;
}
