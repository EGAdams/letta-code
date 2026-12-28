import { describe, expect, test } from "bun:test";
import {
  cardMatches,
  consoleText,
  renderAssignForm,
  renderBody,
  renderSummary,
} from "../abstract/agent-progress-render.js";
import {
  createAgentProgress,
  mergeLines,
  newFormKey,
} from "../boot/agent-progress.js";

const card = (changes = {}) => ({
  name: "codex",
  display_name: "Codex",
  machine_label: "SQMC",
  status: "running",
  color: "green",
  why: "Executing an assignment.",
  role: "<script>",
  model: "",
  heartbeat_at: 90,
  running: [
    {
      task_id: "t_a",
      state: "running",
      operation: "inspect",
      workspace: "w",
      attempts: 1,
      started_at: 10,
      elapsed_seconds: 90,
      last_progress_at: null,
      current_step: "",
      stall_tier: "ok",
      request: null,
      adw_ids: [],
    },
  ],
  queued: [],
  blockers: [],
  blocker_count: 0,
  history: [],
  attention: false,
  operations: ["implement", "inspect"],
  workspaces: ["w"],
  assign_refusal: "",
  ...changes,
});

describe("agent progress rendering", () => {
  test("an unread count says unknown, never zero", () => {
    const html = renderSummary({ registered: 3, blocked_requests: null });
    expect(html).toContain("<strong>3</strong>");
    expect(html).toContain("<strong>unknown</strong>");
    expect(html).not.toContain("<strong>0</strong>");
  });

  test("a task without a checklist gets an indeterminate bar", () => {
    const html = renderBody(card(), 100);
    expect(html).toContain("<progress></progress>");
    expect(html).not.toContain("value=");
    expect(html).not.toContain("%");
    expect(html).not.toContain("<script>");
  });

  test("console lines carry milliseconds, task and phase", () => {
    const text = consoleText([
      { at: 1.25, task_id: "t_a", phase: "progress", message: "read" },
    ]);
    expect(text).toContain(".250  t_a  [progress]  read");
  });

  test("a refused agent gets the reason, not a form", () => {
    const html = renderAssignForm(card({ assign_refusal: "Reserved." }));
    expect(html).toContain("Reserved.");
    expect(html).not.toContain("<form");
  });

  test("the read-only operation is offered first", () => {
    const html = renderAssignForm(card());
    expect(html.indexOf('value="inspect"')).toBeLessThan(
      html.indexOf('value="implement"'),
    );
  });

  test("filters by machine, status and search text", () => {
    expect(cardMatches(card(), { machine: "BATI" })).toBe(false);
    expect(cardMatches(card(), { status: "attention" })).toBe(false);
    expect(cardMatches(card(), { status: "running", text: "t_a" })).toBe(true);
  });

  test("repeated console lines are dropped and late ones sorted in", () => {
    const line = (at) => ({ at, task_id: "t", phase: "tool", message: "m" });
    expect(mergeLines([line(2)], [line(1), line(2)]).map((l) => l.at)).toEqual([
      1, 2,
    ]);
  });

  test("form keys are long enough for the server", () => {
    expect(newFormKey()).toMatch(/^[a-z0-9]{24}$/);
  });
});

describe("agent progress polling", () => {
  test("never overlaps, and only polls while the tab shows", async () => {
    let calls = 0;
    let release;
    let tick;
    const view = {
      active: false,
      classList: { contains: () => view.active },
      querySelector: () => ({ textContent: "" }),
      addEventListener() {},
    };
    const agp = createAgentProgress({
      doc: { getElementById: () => view, hidden: false },
      http: {
        getJSON: () => {
          calls += 1;
          return new Promise((_, reject) => {
            release = () => reject(new Error("down"));
          });
        },
      },
      setTimer: (fn) => {
        tick = fn;
        return 1;
      },
    });
    const first = agp.open();
    const second = agp.refresh();
    expect(second).toBe(first);
    expect(calls).toBe(1);
    release();
    await first;
    tick();
    expect(calls).toBe(1);
    view.active = true;
    tick();
    expect(calls).toBe(2);
    release();
  });
});
