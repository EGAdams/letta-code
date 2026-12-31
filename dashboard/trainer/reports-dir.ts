import { homedir } from "node:os";
import { join } from "node:path";

/**
 * Where Trainer reports are written and read. They quote real receipts, so they
 * live outside this public repository. health/scanner_intake_watchdog.py reads
 * the same setting, with the same default.
 */
export function trainerReportsDir(
  env: Record<string, string | undefined> = process.env,
): string {
  return (
    env.TRAINER_REPORTS_DIR ||
    join(homedir(), ".local/share/letta-dashboard/trainer_reports")
  );
}
