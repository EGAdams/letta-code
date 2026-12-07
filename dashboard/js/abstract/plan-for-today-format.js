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
const PRIORITY_RANK = new Map([
  ["High", 0],
  ["Medium", 1],
  ["Low", 2],
]);
const HEADING_TO_KEY = new Map(
  SECTIONS.map((section) => [section.heading.toLowerCase(), section.key]),
);

export function isExplicitBlocker(task) {
  return task?.status === "blocked" || task?.blocked === true;
}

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
  /^(\s*)- \[([ xX])\]\s+(.*?)\s*(?:\(priority:\s*([^,]+),\s*owner:\s*([^,]*),\s*updated:\s*([^,)]*)(?:,\s*id:\s*([^,)]+))?\))?$/;

export function parsePlan(text) {
  const tasks = [];
  let section = "todo";
  const parents = [];
  for (const rawLine of String(text || "").split(/\r?\n/)) {
    const line = rawLine.trim();
    const heading = line.match(/^##\s+(.*)$/);
    if (heading) {
      section = HEADING_TO_KEY.get(heading[1].trim().toLowerCase()) || section;
      continue;
    }
    const match = rawLine.match(TASK_LINE_RE);
    if (!match) continue;
    const statusKey =
      match[2].toLowerCase() === "x"
        ? "completed"
        : SECTIONS.some((item) => item.key === section)
          ? section
          : "todo";
    const priority = (match[4] || "Medium").trim();
    const task = {
      title: match[3],
      status: statusKey,
      priority: PRIORITIES.includes(priority) ? priority : "Medium",
      owner: (match[5] ?? "EG").trim(),
      updatedAt: (match[6] || "").trim(),
    };
    if (match[7]?.trim()) task.id = match[7].trim();
    const depth = Math.floor(match[1].replace(/\t/g, "  ").length / 2);
    while (parents.length > depth) parents.pop();
    if (parents.length) {
      const parent = parents[parents.length - 1];
      if (!parent.children) parent.children = [];
      parent.children.push(task);
    } else tasks.push(task);
    parents.push(task);
  }
  return tasks;
}

export function serializePlan(dateStr, tasks) {
  const lines = [`# Plan for Today — ${formattedDate(dateStr)}`, ""];
  for (const section of SECTIONS) {
    lines.push(`## ${section.heading}`, "");
    const writeTask = (t, depth = 0) => {
      const priority = PRIORITIES.includes(t.priority) ? t.priority : "Medium";
      const owner = String(t.owner || "EG").trim() || "EG";
      const mark = t.status === "completed" ? "x" : " ";
      const id = t.id ? `, id: ${t.id}` : "";
      lines.push(
        `${"  ".repeat(depth)}- [${mark}] ${t.title} (priority: ${priority}, owner: ${owner}, updated: ${t.updatedAt || ""}${id})`,
      );
      for (const child of t.children || []) writeTask(child, depth + 1);
    };
    for (const t of tasks.filter((task) => task.status === section.key))
      writeTask(t);
    lines.push("");
  }
  return `${lines.join("\n").trimEnd()}\n`;
}

// Return a display-only ordering. The input is never changed, and the index
// tie-breaker keeps both equal priorities and unprioritized tasks stable.
export function sortUncheckedTasks(tasks) {
  return tasks
    .map((task, index) => ({ task, index }))
    .sort((a, b) => {
      const aBlocked = isExplicitBlocker(a.task) ? 0 : 1;
      const bBlocked = isExplicitBlocker(b.task) ? 0 : 1;
      const aRank = PRIORITY_RANK.get(a.task.priority) ?? PRIORITIES.length;
      const bRank = PRIORITY_RANK.get(b.task.priority) ?? PRIORITIES.length;
      return aBlocked - bBlocked || aRank - bRank || a.index - b.index;
    })
    .map(({ task }) => task);
}

export function taskId(task, index = 0) {
  return String(
    task?.id || task?.task_id || `plan-task-${task?.title || index}`,
  );
}

export function flattenTasks(tasks) {
  return tasks.flatMap((task) => [task, ...flattenTasks(task.children || [])]);
}
