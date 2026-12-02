import { describe, expect, test } from "bun:test";
import {
  OpenRequestsChip,
  summarizeRequests,
} from "../implementation/open-requests-chip.js";
import { FakeDocument } from "./_fake-dom.js";

const payload = (open) => ({ requests: { available: true, open } });
const request = (timer, phase = "idle") => ({
  title: "job",
  timer,
  phase,
  since_progress: "12 min",
  next_action: "do it",
});

function fakeDoc() {
  const element = () => ({
    style: {},
    children: [],
    textContent: "",
    appendChild(child) {
      child.parent = this;
      this.children.push(child);
    },
    remove() {
      this.parent.children = this.parent.children.filter((c) => c !== this);
    },
    setAttribute() {},
    addEventListener() {},
  });
  return { body: element(), createElement: element };
}

describe("open requests marker", () => {
  test("keeps the notice in navigation and opens the full ledger without covering the workspace", async () => {
    const doc = new FakeDocument();
    const nav = doc.createElement("nav");
    nav.id = "nav-main";
    doc.body.appendChild(nav);
    let opened = 0;
    const chip = new OpenRequestsChip({
      doc,
      http: {
        getJSON: async () =>
          payload(
            Array.from({ length: 26 }, () => request("escalated", "blocked")),
          ),
      },
      onOpenRequests: () => {
        opened += 1;
      },
      setInterval: null,
    });
    await chip.poll();
    const box = doc.getElementById("open-requests-chip");
    expect(box.parent).toBe(nav);
    expect(box.style.position).not.toBe("fixed");
    expect(box.children).toHaveLength(1);
    expect(box.children[0].textContent).toContain("26");
    box.children[0].click();
    expect(opened).toBe(1);
  });
  test("counts stalled and blocked requests, acknowledged or not", () => {
    const out = summarizeRequests(
      payload([
        request("escalated"),
        request("warning", "blocked"),
        request("ok"),
      ]),
    );
    expect(out.label).toBe(
      "⚠ 2 Bridge requests need attention · 1 idle · 1 blocked",
    );
    expect(out.items[0].next).toBe("do it");
  });

  test("an unreadable gateway is unknown, never clear", () => {
    expect(summarizeRequests({}).label).toContain("unknown");
  });

  test("stays until nothing needs attention, then goes", async () => {
    const doc = fakeDoc();
    let open = [request("escalated")];
    const chip = new OpenRequestsChip({
      doc,
      http: { getJSON: async () => payload(open) },
      setInterval: null,
    });
    await chip.poll();
    await chip.poll();
    expect(doc.body.children.length).toBe(1);
    open = [request("ok")];
    await chip.poll();
    expect(doc.body.children.length).toBe(0);
  });
});
