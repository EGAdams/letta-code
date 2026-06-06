/**
 * Integration test: Scissari web-tool response.
 *
 * Bug scenario (2026-05-27): Scissari called web_fetch_exa repeatedly; lettabot
 * incorrectly attempted multi-agent fallback for a server-side MCP tool, producing
 * stall errors on every web research query. Fixed in lettabot/src/core/bot.ts.
 *
 * To run: LETTA_RUN_SCISSARI_TEST=1 bun test scissari-web-tool-response
 */

import { beforeEach, describe, expect } from "bun:test";
import { getClient } from "../agent/client";
import { AgentTestContext } from "./framework/AgentTestContext";
import { ScissariAgent } from "./framework/agents/ScissariAgent";
import { resetAllLoggers } from "./logger-helpers";

const ctx = new AgentTestContext(ScissariAgent);
const LOGGER_ID = "ScissariWebToolResponse_2026";

const TEST_URL =
  "https://americansjewelry.com/americanjewelry_live_upload_guide.html";

const STALL_FRAGMENTS = [
  "message path to the other agent likely stalled",
  "I ran into an issue completing that request",
  "response was lost during a tool workflow",
];

function isStallError(text: string): boolean {
  const lower = text.toLowerCase();
  return STALL_FRAGMENTS.some((s) => lower.includes(s.toLowerCase()));
}

describe("Scissari web tool response", () => {
  beforeEach(async () => {
    await resetAllLoggers();
  }, 30000);

  ctx.maybeTest(
    "web_fetch_exa call via letta-code produces a user-visible response, not a stall error",
    async () => {
      await ctx.initSettings();
      const logger = await ctx.createLogger(LOGGER_ID, "web-tool-response");
      await logger.clearLogs("ScissariWebToolResponse test started.");

      const prompt = `Fetch this URL and tell me the first section heading: ${TEST_URL}`;
      await logger.log(`Prompt: ${prompt}`);

      const runner = ctx.createStreamRunner({
        new: true,
        yolo: true,
        timeoutMs: 90_000,
      });
      const result = await runner.run(prompt);

      const events = ctx.parser.parseLines(result.stdout);
      const resultText = ctx.parser.extractResultText(events);
      const messageText = ctx.parser.extractMessageText(events);
      const responseText = resultText || messageText;

      await logger.log(
        `exit=${result.exitCode} events=${events.length} resultLen=${resultText.length} msgLen=${messageText.length}`,
      );
      await logger.log(`Result preview: ${responseText.slice(0, 200)}`);

      expect(result.exitCode).toBe(0);
      expect(responseText.trim().length).toBeGreaterThan(0);

      if (isStallError(responseText)) {
        await logger.log(
          `ERROR: response is a stall error: ${responseText.slice(0, 200)}`,
        );
      }
      expect(isStallError(responseText)).toBe(false);
      await logger.log(
        `PASS: Scissari returned user-visible text (${responseText.length} chars) without stall error`,
      );
      await logger.flush();
    },
    { timeout: 120_000 },
  );

  ctx.maybeTest(
    "Exa MCP tool is registered and attached to Scissari",
    async () => {
      await ctx.initSettings();
      const logger = await ctx.createLogger(LOGGER_ID, "web-tool-exa-health");

      const client = await getClient();

      try {
        const toolsPage = await client.tools.list({
          name: "web_fetch_exa",
          limit: 5,
        });
        const tool = toolsPage.items.find((t) => t.name === "web_fetch_exa");
        expect(tool).toBeDefined();
        expect(tool?.tool_type).toBe("external_mcp");
        await logger.log(
          `web_fetch_exa found: id=${tool?.id} type=${tool?.tool_type}`,
        );

        const agentToolsPage = await client.agents.tools.list(
          ScissariAgent.agentId,
          { limit: 50 },
        );
        const attached = agentToolsPage.getPaginatedItems().map((t) => t.name);
        expect(attached).toContain("web_fetch_exa");
        await logger.log("web_fetch_exa attached to Scissari");

        await logger.log(
          "PASS: Exa MCP tool registered and attached to Scissari",
        );
      } catch (err) {
        await logger.log(
          `ERROR: ${err instanceof Error ? err.message : String(err)}`,
        );
        throw err;
      } finally {
        await logger.flush();
      }
    },
    { timeout: 30_000 },
  );
});
