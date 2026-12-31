// agent-progress.js — the "Agent Progress" tab.
//
// Each card is built once and then updated in place, so a refresh never closes
// an expanded card, moves a console's scroll position or clears a half-typed
// assignment. Cards are ordered with CSS `order`, never by moving nodes. Polls
// only while the tab is showing, and never overlaps itself.

import {
  cardMatches,
  consoleText,
  renderAssignForm,
  renderAssignments,
  renderBody,
  renderHeader,
  renderOtherBlocked,
  renderSources,
  renderSummary,
} from "../abstract/agent-progress-render.js";

export const BOARD_URL = "/api/agent-progress";
export const REFRESH_MS = 5000;
const CONSOLE_KEEP = 300;

export function newFormKey(random = Math.random) {
  let key = "";
  while (key.length < 24) key += random().toString(36).slice(2);
  return key.slice(0, 24);
}

export function createAgentProgress({
  doc = document,
  http,
  setTimer = (fn, ms) => setInterval(fn, ms),
}) {
  const view = doc.getElementById("agent-progress");
  const part = (name) => view?.querySelector(`[data-ap="${name}"]`);
  const cards = new Map();

  const AP = {
    board: null,
    inflight: null,
    timer: null,
    filters: { machine: "", status: "", text: "" },

    visible() {
      return Boolean(view?.classList.contains("active")) && !doc.hidden;
    },

    refresh() {
      if (this.inflight) return this.inflight;
      this.inflight = (async () => {
        try {
          this.board = await http.getJSON(BOARD_URL);
          this.render();
          await Promise.all(
            [...cards.values()]
              .filter((c) => c.root.open && c.consoleBox.open)
              .map((c) => this.readConsole(c)),
          );
          // Its own failure says nothing about the cards, so it greys none.
          if ((this.board.assignments || []).some((a) => !isEnded(a.state))) {
            const status = await http
              .getJSON(`${BOARD_URL}/assignments`)
              .catch(() => null);
            if (status) {
              part("assignments").innerHTML = renderAssignments(
                status.assignments,
              );
            }
          }
        } catch (error) {
          const last = this.board
            ? " Showing the last information received."
            : "";
          part("sources").textContent =
            `Agent Progress could not be refreshed: ${error.message}.${last}`;
          this.markUnknown();
        }
      })().finally(() => {
        this.inflight = null;
      });
      return this.inflight;
    },

    render() {
      const board = this.board;
      if (!board) return;
      part("summary").innerHTML = renderSummary(board.summary);
      part("sources").innerHTML = renderSources(board);
      part("assignments").innerHTML = renderAssignments(board.assignments);
      part("other-count").textContent = String(
        board.other_blocked?.length ?? "unknown",
      );
      part("other").innerHTML = renderOtherBlocked(board.other_blocked);
      board.agents.forEach((card, index) => {
        const nodes = cards.get(card.name) || this.create(card);
        const openKeys = new Set(
          [...nodes.body.querySelectorAll("details[open]")].map(
            (d) => d.dataset.key,
          ),
        );
        nodes.card = card;
        nodes.header.innerHTML = renderHeader(card);
        nodes.body.innerHTML = renderBody(card, board.generated_at);
        for (const d of nodes.body.querySelectorAll("details")) {
          if (openKeys.has(d.dataset.key)) d.open = true;
        }
        // Built once; rebuilt only if the agent becomes (un)assignable.
        if (nodes.refusal !== card.assign_refusal) {
          nodes.refusal = card.assign_refusal;
          nodes.assign.innerHTML = renderAssignForm(card);
        }
        nodes.root.style.order = String(index);
      });
      const listed = new Set(board.agents.map((a) => a.name));
      for (const [name, nodes] of cards) {
        if (listed.has(name)) continue;
        nodes.root.remove();
        cards.delete(name);
      }
      this.applyFilters();
      this.fillMachines(board.agents.filter((a) => !a.supervisor));
    },

    // Nothing old may stay green: until a refresh succeeds, states are unknown.
    markUnknown() {
      part("summary").innerHTML = renderSummary({});
      for (const nodes of cards.values()) {
        nodes.header.innerHTML = renderHeader({
          ...nodes.card,
          status: "unknown",
          color: "gray",
          awake: null,
        });
      }
    },

    create(card) {
      const root = doc.createElement("details");
      root.className = "ap-card";
      root.dataset.agent = card.name;
      root.innerHTML = `<summary></summary><div></div>
<details data-part="console"><summary>Execution console</summary>
<label><input type="checkbox" data-part="follow" checked> Follow newest line</label>
<pre class="ap-console">No execution events received for this agent yet.</pre></details>
<details data-part="assign"><summary>Give ${card.name.replace(/[^\w-]/g, "")} a task</summary><div></div></details>`;
      part("cards").appendChild(root);
      const nodes = {
        root,
        header: root.querySelector("summary"),
        body: root.querySelector("div"),
        consoleBox: root.querySelector('[data-part="console"]'),
        follow: root.querySelector('[data-part="follow"]'),
        pre: root.querySelector("pre"),
        assign: root.querySelector('[data-part="assign"] > div'),
        lines: [],
        after: 0,
        formKey: newFormKey(),
        card,
      };
      nodes.consoleBox.addEventListener("toggle", () => {
        if (nodes.consoleBox.open) void this.readConsole(nodes);
      });
      nodes.assign.addEventListener("submit", (event) => {
        event.preventDefault();
        void this.assign(nodes, event.target);
      });
      cards.set(card.name, nodes);
      return nodes;
    },

    async readConsole(nodes) {
      if (nodes.reading) return;
      nodes.reading = true;
      try {
        const reply = await http.getJSON(
          `${BOARD_URL}/console?agent=${encodeURIComponent(nodes.card.name)}&after=${nodes.after}`,
        );
        if (reply.note) {
          nodes.pre.textContent = reply.note;
          return;
        }
        if (!reply.lines.length) return;
        nodes.after = Math.max(nodes.after, reply.lines.at(-1).at);
        nodes.lines = mergeLines(nodes.lines, reply.lines).slice(-CONSOLE_KEEP);
        const text = consoleText(nodes.lines);
        // Rewriting unchanged text would wipe a selection being copied.
        if (nodes.pre.textContent === text) return;
        const top = nodes.pre.scrollTop;
        nodes.pre.textContent = text;
        nodes.pre.scrollTop = nodes.follow.checked
          ? nodes.pre.scrollHeight
          : top;
      } catch (error) {
        nodes.pre.textContent = `${consoleText(nodes.lines)}\n(console could not be refreshed: ${error.message})`;
      } finally {
        nodes.reading = false;
      }
    },

    async assign(nodes, form) {
      if (nodes.sending) return;
      nodes.sending = true;
      const field = (name) => form.elements[name].value.trim();
      const output = form.elements.result;
      output.textContent = "Sending…";
      try {
        const reply = await http.postJSON(`${BOARD_URL}/assign`, {
          agent: nodes.card.name,
          title: field("title"),
          instructions: field("instructions"),
          operation: field("operation"),
          workspace: field("workspace"),
          request_id: field("request_id"),
          form_key: nodes.formKey,
        });
        if (!reply.ok) {
          output.textContent = `Not sent: ${reply.error}`;
          return;
        }
        output.textContent = `The Bridge accepted it as ${reply.task_id} (${reply.state}). Accepted is not finished.`;
        nodes.formKey = newFormKey();
        form.reset();
        await this.refresh();
      } catch (error) {
        output.textContent = `No confirmation: ${error.message}. Pressing Assign again will not send it twice.`;
      } finally {
        nodes.sending = false;
      }
    },

    applyFilters() {
      for (const nodes of cards.values()) {
        nodes.root.hidden = !cardMatches(nodes.card, this.filters);
      }
    },

    fillMachines(agents) {
      const select = part("machine");
      const names = [...new Set(agents.map((a) => a.machine_label))].sort();
      if (select.dataset.names === names.join("|")) return;
      select.dataset.names = names.join("|");
      select.innerHTML = `<option value="">All machines</option>${names
        .map((n) => `<option>${n.replace(/</g, "&lt;")}</option>`)
        .join("")}`;
      select.value = this.filters.machine;
    },

    open() {
      this.timer ??= setTimer(() => {
        if (this.visible()) void this.refresh();
      }, REFRESH_MS);
      return this.refresh();
    },
  };

  view?.addEventListener("input", (event) => {
    const name = event.target.dataset?.ap;
    if (name === "machine" || name === "status" || name === "text") {
      AP.filters[name] = event.target.value;
      AP.applyFilters();
    }
  });

  return AP;
}

export function mergeLines(old, fresh) {
  const byKey = new Map(
    [...old, ...fresh].map((l) => [
      `${l.at}|${l.task_id}|${l.phase}|${l.message}`,
      l,
    ]),
  );
  return [...byKey.values()].sort((a, b) => a.at - b.at);
}

function isEnded(state) {
  return ["succeeded", "failed", "cancelled", "completed"].includes(state);
}
