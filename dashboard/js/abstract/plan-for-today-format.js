// plan-for-today-format.js — the pure data shape for the daily checklist:
// task <-> markdown line, and the day's note <-> task array. No DOM, no
// fetch, so it is unit-testable without a browser (mirrors
// note-command-contracts.js's split from its DOM-owning renderer).

export const STEM = "plan-for-today";
export const SECTIONS = [
  { key: "todo", heading: "To Do" },
  { key: "in_progress", heading: "In Progress" },
  { key: "completed", heading: "Completed" },
  { key: "blocked", heading: "Blocked" },
];
export const PRIORITIES = ["Low", "Medium", "High"];
const HEADING_TO_KEY = new Map(
  SECTIONS.map((section) => [section.heading.toLowerCase(), section.key]),
);

const pad = (n) => String(n).padStart(2, "0");

export function todayDateStr(now = new Date()) {
  return `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}`;
}

export function formattedDate(dateStr) {
  const [y, m, d] = dateStr.split("-").map(Number);
  return new Date(y, m - 1, d).toLocaleDateString(undefined, {
    year: "numeric",
    month: "long",
    day: "numeric",
  });
}

export function timestamp(now = new Date()) {
  return `${todayDateStr(now)} ${pad(now.getHours())}:${pad(now.getMinutes())}`;
}

// Documented facts for 2026-11-18 only (see the Nov-18 work-log handoff) — any
// other date opens to an empty checklist rather than reusing this day's items.
export function seedTasks(dateStr) {
  if (dateStr !== "2026-11-18") return [];
  const ts = timestamp();
  const task = (title, status, priority) => ({
    title,
    status,
    priority,
    owner: "EG",
    updatedAt: ts,
  });
  return [
    task("Verify Chrome on SQMC", "completed", "Low"),
    task("Open Notes", "completed", "Low"),
    task("Save work log", "completed", "Medium"),
    task('Investigate missing "What We\'re Working On"', "completed", "Medium"),
    task(
      'Retry failed "What We\'re Working On" build (t_64d5fb184adc846ae4fc5adf)',
      "todo",
      "High",
    ),
    task(
      "Review 43 pending dashboard file changes before deployment",
      "todo",
      "High",
    ),
    task("Verify dashboard after deploying", "todo", "High"),
    task("Review bank snapshot ADWs", "todo", "Medium"),
    task("End-of-day work log", "todo", "Medium"),
  ];
}

// "- [ ] Title (priority: X, owner: Y, updated: Z)" — the keyworded tail lets
// a title that itself contains parentheses (e.g. a task ID) round-trip intact,
// since only a tail matching this exact shape is treated as metadata.
const TASK_LINE_RE =
  /^- \[([ xX])\]\s+(.*?)\s*(?:\(priority:\s*([^,]+),\s*owner:\s*([^,]*),\s*updated:\s*([^)]+)\))?$/;

export function parsePlan(text) {
  const tasks = [];
  let section = "todo";
  for (const rawLine of String(text || "").split(/\r?\n/)) {
    const line = rawLine.trim();
    const heading = line.match(/^##\s+(.*)$/);
    if (heading) {
      section = HEADING_TO_KEY.get(heading[1].trim().toLowerCase()) || section;
      continue;
    }
    const match = line.match(TASK_LINE_RE);
    if (!match) continue;
    const statusKey = SECTIONS.some((item) => item.key === section)
      ? section
      : "todo";
    const priority = (match[3] || "Medium").trim();
    tasks.push({
      title: match[2],
      status: statusKey,
      priority: PRIORITIES.includes(priority) ? priority : "Medium",
      owner: (match[4] ?? "EG").trim(),
      updatedAt: (match[5] || "").trim(),
    });
  }
  return tasks;
}

export function serializePlan(dateStr, tasks) {
  const lines = [`# Plan for Today — ${formattedDate(dateStr)}`, ""];
  for (const section of SECTIONS) {
    lines.push(`## ${section.heading}`, "");
    for (const t of tasks.filter((task) => task.status === section.key)) {
      const priority = PRIORITIES.includes(t.priority) ? t.priority : "Medium";
      const owner = String(t.owner || "EG").trim() || "EG";
      const mark = t.status === "completed" ? "x" : " ";
      lines.push(
        `- [${mark}] ${t.title} (priority: ${priority}, owner: ${owner}, updated: ${t.updatedAt || ""})`,
      );
    }
    lines.push("");
  }
  return `${lines.join("\n").trimEnd()}\n`;
}
