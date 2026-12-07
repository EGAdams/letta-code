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

test("Bridge project rows expose nested tasks and explicit recovery dependencies", () => {
  const html = renderWorkingRequests({
    requests: {
      available: true,
      open: [
        {
          request_id: "felicia-cashy-fifth-third",
          title: "Cashy — Fifth Third login recovery",
          phase: "recovering",
          newly_imported: true,
          dependencies: [
            "R46 Chrome debugger permission",
            "foreground same bank window",
          ],
          supervisor_flag: "stalled-login",
          recovery_action: "recover window/session desync",
          tasks: [
            {
              title: "Verify login and account dashboard",
              state: "waiting",
              dependencies: ["No blind clicks"],
              children: [
                {
                  title:
                    "Retrieve and repeat-check Essential Checking 5938 new transactions",
                  state: "queued",
                },
              ],
            },
          ],
        },
      ],
    },
  });
  expect(html).toContain("R46 Chrome debugger permission");
  expect(html).toContain("foreground same bank window");
  expect(html).toContain("Verify login and account dashboard");
  expect(html).toContain(
    "Retrieve and repeat-check Essential Checking 5938 new transactions",
  );
  expect(html).toContain("stalled-login");
  expect(html).toContain("worker-request-newly-imported");
  expect(html).toContain("No blind clicks");
});

test("Felicia substeps are collapsed, stable, accessible accordions with evidence and action items", () => {
  const html = renderWorkingRequests({
    requests: {
      available: true,
      open: [
        {
          request_id: "t_f4e4ab60ab996f0847ec8149",
          title: "Felicia task",
          phase: "blocked",
          child_tasks: [
            {
              task_id: "verify",
              title: "Verify intake",
              owner: "Felicia",
              status: "in_progress",
              acceptance_evidence: ["report.html"],
              smaller_action_items: [
                { id: "proof", title: "Capture proof", state: "todo" },
              ],
            },
          ],
        },
      ],
    },
  });
  expect(html).toContain(
    'id="request-task-t_f4e4ab60ab996f0847ec8149-0-verify"',
  );
  expect(html).toContain(
    'aria-controls="request-task-t_f4e4ab60ab996f0847ec8149-0-verify-content"',
  );
  expect(html).not.toContain('open=""');
  expect(html).toContain("Felicia");
  expect(html).toContain("report.html");
  expect(html).toContain("Capture proof");
});

test("historical rows are not given newly imported styling", () => {
  const html = renderWorkingRequests({
    requests: {
      available: true,
      open: [{ request_id: "old", title: "Old", phase: "queued" }],
    },
  });
  expect(html).not.toContain("worker-request-newly-imported");
});

test("only explicitly blocked requests get blocker styling", () => {
  const html = renderWorkingRequests({
    requests: {
      available: true,
      open: [
        { request_id: "blocked", title: "Blocked", phase: "blocked" },
        {
          request_id: "high",
          title: "High priority",
          phase: "queued",
          priority: "High",
        },
      ],
    },
  });
  expect(html).toContain("worker-request-blocker");
  expect(html).toContain('data-request-id="high"');
  expect(html.match(/worker-request-blocker/g)?.length).toBe(1);
});
