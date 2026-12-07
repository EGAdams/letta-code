import { describe, expect, test } from "bun:test";
import {
  flattenTasks,
  isExplicitBlocker,
  parsePlan,
  serializePlan,
  sortUncheckedTasks,
  taskId,
  todayDateStr,
} from "../abstract/plan-for-today-format.js";
import { shouldApplyRemotePlan } from "../boot/plan-for-today.js";

describe("Plan for Today markdown contract", () => {
  test("sorts displayed unchecked tasks by priority stably without changing input", () => {
    const low = { title: "low", priority: "Low" };
    const missing = { title: "missing" };
    const high = { title: "high", priority: "High" };
    const medium = { title: "medium", priority: "Medium" };
    const tasks = [low, missing, high, medium, { title: "missing 2" }];
    const blocker = {
      title: "blocked low",
      priority: "Low",
      status: "blocked",
    };
    tasks.push(blocker);

    expect(sortUncheckedTasks(tasks)).toEqual([
      blocker,
      high,
      medium,
      low,
      missing,
      tasks[4],
    ]);
    expect(tasks).toEqual([low, missing, high, medium, tasks[4], blocker]);
    expect(isExplicitBlocker(high)).toBe(false);
    expect(isExplicitBlocker(blocker)).toBe(true);
  });

  test("keeps a task identity stable when priority sorting changes its index", () => {
    const task = { title: "Active task", status: "in_progress" };
    expect(taskId(task, 0)).toBe(taskId(task, 9));
  });

  test("round-trips sections and task metadata, including parentheses in titles", () => {
    const text = serializePlan("2026-11-18", [
      {
        title: "Retry build (t_123)",
        status: "in_progress",
        priority: "High",
        owner: "Mazda",
        updatedAt: "2026-11-18 09:30",
      },
      {
        title: "Ship it",
        status: "completed",
        priority: "Low",
        owner: "EG",
        updatedAt: "2026-11-18 10:00",
      },
    ]);

    expect(parsePlan(text)).toEqual([
      {
        title: "Retry build (t_123)",
        status: "in_progress",
        priority: "High",
        owner: "Mazda",
        updatedAt: "2026-11-18 09:30",
      },
      {
        title: "Ship it",
        status: "completed",
        priority: "Low",
        owner: "EG",
        updatedAt: "2026-11-18 10:00",
      },
    ]);
  });

  test("normalizes unknown metadata without losing the task", () => {
    expect(
      parsePlan(
        "## Blocked\n- [ ] Work (priority: urgent, owner: , updated: now)",
      ),
    ).toEqual([
      {
        title: "Work",
        status: "blocked",
        priority: "Medium",
        owner: "",
        updatedAt: "now",
      },
    ]);
  });

  test("round-trips nested tasks, IDs, checkbox state, and legacy flat tasks", () => {
    const tasks = [
      {
        id: "root-1",
        title: "Root",
        status: "todo",
        priority: "High",
        owner: "EG",
        updatedAt: "now",
        children: [
          {
            id: "child-1",
            title: "Child",
            status: "completed",
            priority: "Low",
            owner: "EG",
            updatedAt: "now",
          },
        ],
      },
    ];
    expect(parsePlan(serializePlan("2026-11-18", tasks))).toEqual(tasks);
    expect(flattenTasks(tasks).map((task) => task.id)).toEqual([
      "root-1",
      "child-1",
    ]);
    expect(parsePlan("## To Do\n- [ ] Legacy task")).toEqual([
      {
        title: "Legacy task",
        status: "todo",
        priority: "Medium",
        owner: "EG",
        updatedAt: "",
      },
    ]);
  });

  test("uses the local calendar date", () => {
    expect(todayDateStr(new Date(2026, 10, 18))).toBe("2026-11-18");
  });

  test("applies a changed remote revision for a clean visible client", () => {
    expect(
      shouldApplyRemotePlan({
        localRevision: "rev-1",
        remoteRevision: "rev-2",
        hasDraft: false,
        writeInFlight: false,
      }),
    ).toBe(true);
  });

  test("does not clobber a dirty draft or an active save", () => {
    for (const state of [
      { hasDraft: true, writeInFlight: false },
      { hasDraft: false, writeInFlight: true },
    ]) {
      expect(
        shouldApplyRemotePlan({
          localRevision: "rev-1",
          remoteRevision: "rev-2",
          ...state,
        }),
      ).toBe(false);
    }
  });

  test("does not treat a revision conflict as a remote refresh", () => {
    expect(
      shouldApplyRemotePlan({
        localRevision: "rev-2",
        remoteRevision: "rev-2",
        hasDraft: false,
        writeInFlight: false,
      }),
    ).toBe(false);
  });
});
