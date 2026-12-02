import { describe, expect, test } from "bun:test";
import {
  parsePlan,
  serializePlan,
  todayDateStr,
} from "../abstract/plan-for-today-format.js";
import { shouldApplyRemotePlan } from "../boot/plan-for-today.js";

describe("Plan for Today markdown contract", () => {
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
