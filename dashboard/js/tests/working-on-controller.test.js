import { describe, expect, test } from "bun:test";
import { createWorkingOn } from "../boot/working-on.js";

function fakeDoc() {
  const body = {
    html: "",
    listeners: {},
    get innerHTML() {
      return this.html;
    },
    set innerHTML(v) {
      this.html = v;
    },
    addEventListener(type, fn) {
      this.listeners[type] = fn;
    },
    // The controller keeps open <details> open across a re-render; this fake has none.
    querySelectorAll() {
      return [];
    },
  };
  return {
    body,
    doc: { getElementById: (id) => (id === "working-on-body" ? body : null) },
  };
}

function fakeHttp(answers) {
  const queue = [...answers];
  let calls = 0;
  return {
    calls: () => calls,
    getJSON: async () => {
      calls += 1;
      const next = queue.shift();
      if (next instanceof Error) throw next;
      return next;
    },
  };
}

const REQUESTS_PAYLOAD = {
  requests: {
    available: true,
    open: [
      {
        request_id: "rq_1",
        title: "Add live dashboard tab",
        client: "oauth: ChatGPT",
        phase: "implementing",
        timer: "ok",
        responsible: "browser agent",
      },
    ],
    recently_closed: [],
  },
};

describe("What We're Working On controller", () => {
  test("open() fetches once and renders the real request ledger", async () => {
    const { doc, body } = fakeDoc();
    const http = fakeHttp([REQUESTS_PAYLOAD]);
    const wok = createWorkingOn({ doc, http });
    await wok.open();
    expect(http.calls()).toBe(1);
    expect(body.innerHTML).toContain("Add live dashboard tab");
    expect(body.innerHTML).toContain("browser agent");
  });

  test("the Refresh button re-fetches rather than reusing stale data", async () => {
    const { doc, body } = fakeDoc();
    const closed = {
      requests: {
        available: true,
        open: [],
        recently_closed: [{ title: "Old request", state: "succeeded" }],
      },
    };
    const http = fakeHttp([REQUESTS_PAYLOAD, closed]);
    const wok = createWorkingOn({ doc, http });
    await wok.open();
    expect(body.innerHTML).toContain("Add live dashboard tab");
    await body.listeners.click({ target: { closest: () => ({}) } });
    expect(http.calls()).toBe(2);
    expect(body.innerHTML).toContain("No open requests");
    expect(body.innerHTML).toContain("Old request");
  });

  test("a fetch failure is shown as unavailable, never as invented data", async () => {
    const { doc, body } = fakeDoc();
    const http = fakeHttp([new Error("gateway unreachable")]);
    const wok = createWorkingOn({ doc, http });
    await wok.open();
    expect(body.innerHTML).toContain("Request failed: gateway unreachable");
    expect(body.innerHTML).not.toContain("No open requests");
  });

  test("overlapping refreshes join the one already in flight", async () => {
    const { doc } = fakeDoc();
    const http = fakeHttp([REQUESTS_PAYLOAD]);
    const wok = createWorkingOn({ doc, http });
    const first = wok.refresh();
    const second = wok.refresh();
    await Promise.all([first, second]);
    expect(http.calls()).toBe(1);
  });
});
