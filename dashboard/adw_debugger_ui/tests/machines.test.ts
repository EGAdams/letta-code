import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

// The Object Debugger's Supervisors panel and the Terminal tab must offer the same machines.
const list = (file: string, pattern: RegExp): string[] =>
  JSON.parse(
    readFileSync(resolve(process.cwd(), file), "utf8").match(pattern)![1],
  );

describe("supervisor machines", () => {
  it("offers every machine the Terminal tab reads, Dad's computer included", () => {
    const terminal = list(
      "../js/implementation/dom-live-activity.js",
      /const MACHINES = (\[[^\]]*\])/,
    );
    const panel = list("src/main.ts", /machines: (\[[^\]]*\])/);
    expect(terminal).toContain("DAD");
    expect(panel.filter(Boolean).sort()).toEqual([...terminal].sort());
  });
});
