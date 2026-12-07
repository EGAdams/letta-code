import { describe, expect, test } from "bun:test";
import {
  markReviewed,
  readReviewedIds,
} from "../abstract/recent-transaction-review.interface.js";

describe("Recent Transactions review marker", () => {
  test("persists IDs independently of transaction dates", () => {
    const storage = { getItem: () => '["12"]' };
    const ids = readReviewedIds(storage);
    expect(ids.has("12")).toBe(true);
    expect(ids.has("2026-12-05")).toBe(false);
    expect(markReviewed(ids, 99)).toEqual(new Set(["12", "99"]));
  });

  test("fails closed for corrupt browser state", () => {
    expect(readReviewedIds({ getItem: () => "not-json" }).size).toBe(0);
  });
});
