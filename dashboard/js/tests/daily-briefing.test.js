import { expect, test } from "bun:test";
import { dailyBriefing } from "../abstract/daily-briefing.js";
import { OpenRequestsChip } from "../implementation/open-requests-chip.js";

test("briefing leads main navigation alongside existing views", async () => {
  const html = await Bun.file(import.meta.dir + "/../../dashboard.html").text();
  const tabs = [...html.matchAll(/data-nav="main" data-target="([^"]+)"/g)].map(
    (m) => m[1],
  );
  expect(tabs[0]).toBe("daily-briefing");
  for (const id of [
    "daily-briefing",
    "notes",
    "working-on",
    "agent-progress",
  ]) {
    expect(tabs).toContain(id);
    expect(html).toContain('id="' + id + '" class="view');
  }
  expect(html).toContain("Proposed roles");
});

test("only three explicit EG blockers and two concise priority reports", () => {
  const open = [
    {
      title: "Technical backlog",
      blocked_owner: "agent",
      blocked_on: "EG mentioned",
    },
    ...[1, 2, 3, 4].map((i) => ({
      title: "Choice " + i,
      blocked_owner: "EG",
      blocked_on: "Approve?",
    })),
    { title: "Tax return" },
    {
      title: "Tax preparation",
      blocked_owner: "Mazda",
      blocked_on: "<missing>",
      progress_note: "Sorted",
    },
    {
      title: "Supervisor reliability",
      responsible: "Sheila",
      since_progress_seconds: 90000,
    },
  ];
  const html = dailyBriefing({ available: true, open, fetched_at: 10 }, 400);
  expect(html.match(/<li>/g)).toHaveLength(3);
  expect(html.match(/<h4>/g)).toHaveLength(2);
  expect(html).not.toMatch(/Technical backlog|Choice 4|Tax return|<missing>/);
  for (const value of [
    "Stale snapshot",
    "Sorted",
    "Mazda",
    "&lt;missing&gt;",
    "Sheila",
    "stale progress",
  ])
    expect(html).toContain(value);
});

test("poll failure replaces old decisions with unknown status", async () => {
  let html;
  const requests = {
    available: true,
    open: [{ blocked_owner: "EG", blocked_on: "Review" }],
  };
  const http = { getJSON: async () => ({ requests }) };
  const chip = new OpenRequestsChip({
    http,
    onSnapshot: (state) => {
      html = dailyBriefing(state);
    },
  });
  await chip.poll();
  expect(html).toContain("Snapshot age unverified");
  expect(html).toContain("Review");
  http.getJSON = async () => {
    throw Error("offline");
  };
  await chip.poll();
  expect(html).toContain("Open requests unavailable");
  expect(html).not.toMatch(/Review|No blockers/);
});
