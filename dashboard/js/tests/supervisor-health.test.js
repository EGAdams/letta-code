import { describe, expect, test } from "bun:test";
import {
  renderSupervisorHealth,
  supervisorColour,
} from "../abstract/supervisor-health-render.js";
import { mountSupervisorHealth } from "../boot/supervisor-health.js";

const rows = [
  {
    machine: "BATI",
    label: "BATI",
    colour: "green",
    line: "11/11",
    reasons: ["every check passing"],
  },
  {
    machine: "SQMC",
    label: "SQMC",
    colour: "yellow_blink",
    line: "",
    reasons: ["1 handoffs waiting"],
  },
  {
    machine: "R46",
    label: "R46",
    colour: "yellow",
    line: "",
    reasons: ["watchdog: unit:x recovered"],
  },
  {
    machine: "DAD",
    label: "Dad's computer",
    colour: "red",
    line: "",
    reasons: ["watchdog: watch failed"],
  },
];

describe("supervisor health render", () => {
  test("each machine keeps its own colour class", () => {
    const html = renderSupervisorHealth({
      available: true,
      machines: rows,
      fetched_at: 1,
    });
    const colours = [...html.matchAll(/data-colour="([^"]+)"/g)].map(
      (m) => m[1],
    );
    expect(colours).toEqual(["green", "yellow_blink", "yellow", "red"]);
    for (const c of colours) expect(html).toContain(`sv-chip sv-${c}`);
    expect(html).toContain("Needs a person");
    expect(html).toContain("Waiting on another agent");
  });

  test("an unknown colour or a missing payload is red, never green", () => {
    expect(supervisorColour({ colour: "purple" })).toBe("red");
    expect(supervisorColour(undefined)).toBe("red");
    expect(renderSupervisorHealth(null)).toContain("sv-red");
    expect(
      renderSupervisorHealth({ available: false, reason: "down" }),
    ).toContain("down");
    expect(renderSupervisorHealth({ available: true, machines: [] })).toContain(
      "sv-red",
    );
  });

  test("text is escaped", () => {
    const html = renderSupervisorHealth({
      available: true,
      machines: [
        { machine: "<b>", colour: "green", line: "<i>", reasons: ["<script>"] },
      ],
    });
    expect(html).not.toContain("<script>");
    expect(html).not.toContain("<i>");
  });
});

describe("mounting", () => {
  function el(tag) {
    return {
      tag,
      children: [],
      innerHTML: "",
      appendChild(c) {
        this.children.push(c);
      },
      querySelector() {
        return this.body;
      },
    };
  }

  test("the panel reads its endpoint whenever the tab refreshes", async () => {
    const inserted = [];
    const section = {
      querySelector: () => null,
      firstChild: null,
      insertBefore(node) {
        inserted.push(node);
      },
    };
    const doc = {
      head: el("head"),
      getElementById: (id) => (id === "working-on" ? section : null),
      createElement: (tag) => el(tag),
    };
    const asked = [];
    const http = {
      async getJSON(url) {
        asked.push(url);
        return { available: true, machines: rows };
      },
    };
    let ledger = 0;
    const wok = {
      refresh() {
        ledger += 1;
        return Promise.resolve();
      },
    };
    const panel = mountSupervisorHealth({ doc, http, wok });
    expect(inserted[0].id).toBe("supervisor-health");
    inserted[0].body = el("div");
    await wok.refresh();
    await panel.inflight;
    expect(ledger).toBe(1);
    expect(asked).toEqual(["/api/supervisor-health"]);
    expect(inserted[0].body.innerHTML).toContain('data-supervisor="DAD"');
  });
});
