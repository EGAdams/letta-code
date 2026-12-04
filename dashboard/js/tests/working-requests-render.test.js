import { expect, test } from "bun:test";
import { renderWorkingRequests } from "../abstract/working-requests-render.js";

test("every request is reachable, with the next step and latest progress kept separate", () => {
  const html = renderWorkingRequests({
    requests: {
      available: true,
      open: Array.from({ length: 26 }, (_, i) => ({
        request_id: `rq_${i}`,
        title: `Job ${i}`,
        phase: "blocked",
        timer: "escalated",
        since_progress_seconds: 90000,
        blocked_on: "Check <draft>",
        progress_note: "Code deployed",
        responsible: "operator",
        child_tasks: [{ task_id: "t_1", state: "failed" }],
      })),
    },
  });
  expect((html.match(/data-request-id=/g) || []).length).toBe(26);
  expect(html).toContain("Job 25");
  expect(html).toContain("26 blocked");
  expect(html).toContain("1 day 1 hour");
  expect(html).toContain("Check &lt;draft&gt;");
  expect(html).toContain("Latest progress");
  expect(html).toContain("Code deployed");
  expect(html).toContain("t_1");
  expect(html).not.toContain('open="');
});

test("a failed fetch never leaves an apparently current ledger", () => {
  const html = renderWorkingRequests({
    requests: { available: false, reason: "HTTP <401>" },
  });
  expect(html).toContain("HTTP &lt;401&gt;");
  expect(html).not.toContain("No open requests");
});

test("closed requests retain their reason and do not count as open", () => {
  const html = renderWorkingRequests({
    requests: {
      available: true,
      open: [],
      recently_closed: [
        { title: "Old job", state: "cancelled", outcome: "Superseded" },
      ],
    },
  });
  expect(html).toContain("No open requests");
  expect(html).toContain("Superseded");
});

test("active, blocked, upcoming and older work are kept apart, each request once", () => {
  const job = (request_id, phase, days) => ({
    request_id,
    title: request_id,
    phase,
    since_progress_seconds: days * 86400,
  });
  const html = renderWorkingRequests({
    requests: {
      available: true,
      open: [
        job("rq_old", "blocked", 9),
        job("rq_stuck", "blocked", 1),
        job("rq_next", "queued", 0),
        job("rq_now", "running", 0),
      ],
    },
  });
  const at = (text) => html.indexOf(text);
  expect(at("Active (1)")).toBeLessThan(at('"rq_now"'));
  expect(at('"rq_now"')).toBeLessThan(at("Blocked (1)"));
  expect(at("Blocked (1)")).toBeLessThan(at('"rq_stuck"'));
  expect(at('"rq_stuck"')).toBeLessThan(at("Upcoming (1)"));
  expect(at("Upcoming (1)")).toBeLessThan(at('"rq_next"'));
  expect(at('"rq_next"')).toBeLessThan(at("Older, no progress for 3 days (1)"));
  expect((html.match(/data-request-id=/g) || []).length).toBe(4);
});
