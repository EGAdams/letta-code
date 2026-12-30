import { describe, expect, test } from "bun:test";
import { existsSync, mkdtempSync, rmSync } from "node:fs";
import { homedir, tmpdir } from "node:os";
import { join } from "node:path";
import { trainerReportsDir } from "./reports-dir.ts";

const RUNNER = join(import.meta.dir, "run_mazda_trainer.mjs");
const SDK = "/home/adamsl/claude-code-sdk-ts/dist/index.js"; // the runner imports it by this path

describe("where Trainer reports go", () => {
  test("outside the repository unless TRAINER_REPORTS_DIR says otherwise", () => {
    const home = join(
      homedir(),
      ".local/share/letta-dashboard/trainer_reports",
    );
    expect(trainerReportsDir({})).toBe(home);
    expect(trainerReportsDir({ TRAINER_REPORTS_DIR: "" })).toBe(home);
    expect(trainerReportsDir({ TRAINER_REPORTS_DIR: "/r" })).toBe("/r");
  });

  test.skipIf(!existsSync(SDK))(
    "the Trainer is told to write her report there",
    () => {
      const dir = mkdtempSync(join(tmpdir(), "trainer-reports-"));
      try {
        const args = [
          "--dry-run",
          "--scan-path",
          "/s.jpg",
          "--scanner",
          "Test",
        ];
        const run = Bun.spawnSync(
          [process.execPath, RUNNER, ...args, "--dispatched-at", "1700000000"],
          { env: { ...process.env, TRAINER_REPORTS_DIR: dir } },
        );
        expect(run.stdout.toString()).toContain(
          `MAZDA_TRAINER_REPORT_PATH=${dir}/20231114-221320_Test_d1700000000.md`,
        );
      } finally {
        rmSync(dir, { recursive: true });
      }
    },
  );
});
