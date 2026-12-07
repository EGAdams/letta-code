// plan-for-today.js — a dedicated daily checklist, persisted as a Notes-repository
// markdown file through the existing /api/notes, /api/note-save and /api/note-write
// endpoints (same as the NOTES tab) rather than a new store. One note per day,
// named "<date>_plan-for-today.md" by FilesystemNoteRepository's own date-prefix
// convention; opening the tab on a day that has no such note yet seeds a fresh,
// empty checklist rather than carrying unfinished tasks forward from a prior day.
//
// Parsing/serializing the note text and the 2026-11-18 seed live in
// plan-for-today-format.js (no DOM); this module is only the renderer + the
// fetch calls to the shared Notes endpoints.

import {
  formattedDate,
  isExplicitBlocker,
  PRIORITIES,
  parsePlan,
  SECTIONS,
  STEM,
  seedTasks,
  serializePlan,
  sortUncheckedTasks,
  taskId,
  timestamp,
  todayDateStr,
} from "../abstract/plan-for-today-format.js";

export const PLAN_POLL_MS = 4000;

export function shouldApplyRemotePlan({
  localRevision,
  remoteRevision,
  hasDraft,
  writeInFlight,
}) {
  return Boolean(
    remoteRevision &&
      remoteRevision !== localRevision &&
      !hasDraft &&
      !writeInFlight,
  );
}

export function createPlanForToday({
  doc,
  http,
  win = globalThis,
  pollMs = PLAN_POLL_MS,
}) {
  const dateEl = doc.getElementById("plan-for-today-date");
  const statusEl = doc.getElementById("plan-for-today-status");
  const body = doc.getElementById("plan-for-today-body");
  const form = doc.getElementById("plan-for-today-add-form");
  const titleInput = doc.getElementById("plan-for-today-add-title");
  const prioritySelect = doc.getElementById("plan-for-today-add-priority");
  const ownerInput = doc.getElementById("plan-for-today-add-owner");
  const sortButton = doc.getElementById("plan-for-today-sort");

  let dateStr = todayDateStr();
  let filename = "";
  let revision = "";
  let tasks = [];
  let writeInFlight = false;
  let pollTimer = null;
  let requestInFlight = false;
  let sortUnchecked = false;

  const reason = (error) => error?.message || "the dashboard did not answer";
  const setStatus = (message) => {
    if (statusEl) statusEl.textContent = message;
  };

  const persist = async () => {
    writeInFlight = true;
    const text = serializePlan(dateStr, tasks);
    try {
      const result = filename
        ? await http.postJSON("/api/note-write", {
            filename,
            note: text,
            expected_revision: revision,
          })
        : await http.postJSON("/api/note-save", { filename: STEM, note: text });
      if (!result.ok) {
        setStatus(`Could not save: ${result.error || "unknown error"}`);
        return;
      }
      filename = result.filename || filename;
      revision = result.revision || revision;
      setStatus("Saved.");
    } catch (error) {
      if (String(error?.message || "").startsWith("HTTP 409")) {
        setStatus(
          "This plan changed elsewhere; reloading to protect those edits…",
        );
        writeInFlight = false;
        await load();
        return;
      }
      setStatus(`Could not save: ${reason(error)}`);
    } finally {
      writeInFlight = false;
    }
  };

  const hasDraft = () => {
    const active = doc.activeElement;
    return Boolean(
      active && (form?.contains?.(active) || body?.contains?.(active)),
    );
  };

  const renderTaskRow = (task, index, depth = 0) => {
    const row = doc.createElement("div");
    const id = taskId(task, index);
    const active = task.executionState === "active";
    const blocker = isExplicitBlocker(task);
    row.className = `plan-for-today-row${active ? " notes-deed-review-active-line" : ""}${blocker ? " plan-for-today-blocker" : ""}${task.status === "completed" ? " plan-for-today-completed" : ""}`;
    row.dataset.taskId = id;
    row.style.paddingInlineStart = `${depth * 24 + 8}px`;
    if (active) row.setAttribute("aria-current", "true");
    if (blocker) row.setAttribute("aria-label", `Blocked task: ${task.title}`);

    const checkbox = doc.createElement("input");
    checkbox.type = "checkbox";
    checkbox.checked = task.status === "completed";
    checkbox.setAttribute("aria-label", `Mark "${task.title}" complete`);
    checkbox.addEventListener("change", () => {
      changeStatus(task, checkbox.checked ? "completed" : "todo");
    });

    const title = doc.createElement("span");
    title.className = "plan-for-today-title";
    title.textContent = task.title;

    const prioritySelect = doc.createElement("select");
    prioritySelect.className = `plan-for-today-priority plan-for-today-priority-${String(task.priority).toLowerCase()}`;
    prioritySelect.setAttribute("aria-label", `Priority for "${task.title}"`);
    for (const value of PRIORITIES) {
      const option = doc.createElement("option");
      option.value = value;
      option.textContent = value;
      option.selected = value === task.priority;
      prioritySelect.appendChild(option);
    }
    prioritySelect.addEventListener("change", () => {
      task.priority = prioritySelect.value;
      task.updatedAt = timestamp();
      render();
      void persist();
    });

    const owner = doc.createElement("input");
    owner.type = "text";
    owner.className = "plan-for-today-owner";
    owner.value = task.owner;
    owner.setAttribute("aria-label", `Owner for "${task.title}"`);
    owner.addEventListener("change", () => {
      task.owner = owner.value.trim() || "EG";
      task.updatedAt = timestamp();
      render();
      void persist();
    });

    const statusSelect = doc.createElement("select");
    statusSelect.setAttribute("aria-label", `Status for "${task.title}"`);
    for (const section of SECTIONS) {
      const option = doc.createElement("option");
      option.value = section.key;
      option.textContent = section.heading;
      if (section.key === task.status) option.selected = true;
      statusSelect.appendChild(option);
    }
    statusSelect.addEventListener("change", () => {
      changeStatus(task, statusSelect.value);
    });

    const updated = doc.createElement("span");
    updated.className = "plan-for-today-updated";
    updated.textContent = task.updatedAt ? `Updated ${task.updatedAt}` : "";

    row.append(checkbox, title, prioritySelect, owner, statusSelect, updated);
    const children = task.children || [];
    if (children.length) {
      const details = doc.createElement("details");
      details.className = "plan-for-today-children";
      const summary = doc.createElement("summary");
      summary.textContent = `${children.length} subtask${children.length === 1 ? "" : "s"}`;
      details.appendChild(summary);
      const displayedChildren = sortUnchecked
        ? sortUncheckedTasks(children)
        : children;
      for (const [childIndex, child] of displayedChildren.entries())
        details.appendChild(renderTaskRow(child, childIndex, depth + 1));
      row.appendChild(details);
    }
    return row;
  };

  const render = () => {
    if (dateEl)
      dateEl.textContent = `Plan for Today — ${formattedDate(dateStr)}`;
    if (!body) return;
    for (const child of [...body.children]) child.remove();
    for (const section of SECTIONS) {
      const group = tasks.filter((task) => task.status === section.key);
      const displayedGroup =
        sortUnchecked && section.key !== "completed"
          ? sortUncheckedTasks(group)
          : group;
      const wrap = doc.createElement("div");
      wrap.className = "plan-for-today-section";
      const heading = doc.createElement("h3");
      heading.textContent = `${section.heading} (${displayedGroup.length})`;
      wrap.appendChild(heading);
      if (!displayedGroup.length) {
        const empty = doc.createElement("p");
        empty.className = "am-dim";
        empty.textContent = "Nothing here.";
        wrap.appendChild(empty);
      }
      for (const [index, task] of displayedGroup.entries())
        wrap.appendChild(renderTaskRow(task, index));
      body.appendChild(wrap);
    }
  };

  sortButton?.addEventListener("click", () => {
    const activeId = [...(body?.querySelectorAll("[data-task-id]") || [])].find(
      (row) => row.getAttribute("aria-current") === "true",
    )?.dataset.taskId;
    sortUnchecked = true;
    render();
    if (activeId)
      [...(body?.querySelectorAll("[data-task-id]") || [])]
        .find((row) => row.dataset.taskId === activeId)
        ?.scrollIntoView?.({ block: "nearest" });
  });

  const changeStatus = (task, status) => {
    if (task.status === status) return;
    task.status = status;
    task.updatedAt = timestamp();
    render();
    void persist();
  };

  const addTask = async (event) => {
    event?.preventDefault?.();
    const title = (titleInput?.value || "").trim();
    if (!title) {
      setStatus("Type a task title first.");
      return;
    }
    tasks.push({
      id: `plan-${dateStr}-${Date.now()}`,
      title,
      status: "todo",
      priority: prioritySelect?.value || "Medium",
      owner: (ownerInput?.value || "").trim() || "EG",
      updatedAt: timestamp(),
    });
    if (titleInput) titleInput.value = "";
    render();
    await persist();
  };

  const load = async ({ quiet = false } = {}) => {
    if (requestInFlight || writeInFlight || (quiet && hasDraft())) return;
    requestInFlight = true;
    if (!quiet) setStatus("Loading…");
    dateStr = todayDateStr();
    try {
      const listResult = await http.getJSON(`/api/notes?_read=${Date.now()}`);
      const names = listResult.notes || [];
      const match = names.find(
        (name) =>
          name.startsWith(`${dateStr}_`) && name.endsWith(`_${STEM}.md`),
      );
      if (match) {
        const noteResult = await http.getJSON(
          `/api/notes?filename=${encodeURIComponent(match)}&_read=${Date.now()}`,
        );
        filename = match;
        revision = noteResult.revision || "";
        tasks = parsePlan(noteResult.note || "");
        render();
        if (!quiet) setStatus("Loaded.");
      } else {
        filename = "";
        revision = "";
        tasks = seedTasks(dateStr);
        render();
        await persist();
      }
    } catch (error) {
      if (!quiet) setStatus(`Could not load Plan for Today: ${reason(error)}`);
    } finally {
      requestInFlight = false;
    }
  };

  const poll = async () => {
    if (!filename || requestInFlight || writeInFlight || hasDraft()) return;
    requestInFlight = true;
    try {
      const result = await http.getJSON(
        `/api/notes?filename=${encodeURIComponent(filename)}&_read=${Date.now()}`,
      );
      const remoteRevision = result.revision || "";
      if (
        !shouldApplyRemotePlan({
          localRevision: revision,
          remoteRevision,
          hasDraft: hasDraft(),
          writeInFlight,
        })
      )
        return;
      revision = remoteRevision;
      tasks = parsePlan(result.note || "");
      render();
      setStatus("Updated from another client.");
    } catch {
      // A transient offline/error state must not disturb the current plan.
    } finally {
      requestInFlight = false;
    }
  };

  const startPollingIfVisible = () => {
    if (!view?.classList.contains("active") || pollTimer !== null) return;
    pollTimer = win.setInterval(() => void poll(), pollMs);
  };
  const stopPolling = () => {
    if (pollTimer === null) return;
    win.clearInterval(pollTimer);
    pollTimer = null;
  };

  const view = doc.getElementById("plan-for-today");
  if (view && typeof win.MutationObserver === "function") {
    new win.MutationObserver(() => {
      if (view.classList.contains("active")) startPollingIfVisible();
      else stopPolling();
    }).observe(view, { attributes: true, attributeFilter: ["class"] });
  }
  if (view?.classList.contains("active")) startPollingIfVisible();

  form?.addEventListener("submit", addTask);

  return { load, poll, startPollingIfVisible, stopPolling };
}
