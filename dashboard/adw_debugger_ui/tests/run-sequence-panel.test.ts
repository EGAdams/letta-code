import { mount } from "@vue/test-utils";
import { describe, expect, it } from "vitest";
import { DebuggerController } from "../src/controller";
import { FixedRunPolicy } from "../src/domain/run-selection";
import { ProgressTimeoutStallPolicy } from "../src/domain/stall-policy";
import { NoLegacyTerminal, NothingCleared } from "../src/infra/embedded";
import { PollingEventSource } from "../src/infra/polling-event-source";
import { LastGoodDiagramRenderer } from "../src/infra/safe-renderer";
import RunSequencePanel from "../src/ui/RunSequencePanel.vue";
import {
  at,
  constructed,
  ended,
  ev,
  FakeClock,
  FakeTimer,
  ManualSource,
  page,
  run,
  ScriptedHttp,
  started,
} from "./fixtures";

function embedded(runId: string) {
  const source = new ManualSource();
  const controller = new DebuggerController({
    source,
    clock: new FakeClock(),
    cleared: new NothingCleared(),
    legacy: new NoLegacyTerminal(),
    timer: new FakeTimer(),
    selection: new FixedRunPolicy(runId),
    stall: new ProgressTimeoutStallPolicy(),
    renderer: new LastGoodDiagramRenderer(),
  });
  controller.start();
  return { source, controller };
}

describe("one-run embed", () => {
  it("stays on the run it was given, even when a newer run appears", () => {
    const { source, controller } = embedded("r1");
    let runId: string | null = null;
    controller.subscribe((view) => {
      runId = view.runId;
    });
    source.push(
      page(
        [run("r1", "success"), run("r2", "running", 5)],
        [...constructed("r1", "a", "a"), ...constructed("r2", "a", "a", 5)],
        { bootstrap: true },
      ),
    );
    expect(runId).toBe("r1");
  });

  it("opens a phase's console on click, switches on another phase, closes on the same phase", async () => {
    const { source, controller } = embedded("r1");
    source.push(
      page(
        [run("r1")],
        [
          ...constructed("r1", "a", "a"),
          ...constructed("r1", "b", "b"),
          ...started("r1", "a", "a", 1),
          ...started("r1", "b", "b", 2),
        ],
        { bootstrap: true },
      ),
    );
    const wrapper = mount(RunSequencePanel, { props: { controller } });
    await wrapper.vm.$nextTick();
    expect(wrapper.find('[data-field="popup"]').exists()).toBe(false);
    const phase = (name: string) =>
      wrapper
        .findAll('.sd-titles-top [data-participant="phase"]')
        .find((b) => b.find(".sd-name").text() === name)!;

    await phase("a").trigger("click");
    const popup = () => wrapper.find('[data-field="popup"]');
    expect(popup().exists()).toBe(true);
    expect(popup().text()).toContain("> a");
    expect(popup().text()).not.toContain("> b");

    await phase("b").trigger("click");
    expect(popup().text()).toContain("> b");
    expect(popup().text()).not.toContain("> a");

    await phase("b").trigger("click");
    expect(popup().exists()).toBe(false);
    wrapper.unmount();
  });

  it("opens the failed return arrow with the recorded step error", async () => {
    const { source, controller } = embedded("failed-step");
    const id = "failed-step";
    source.push(
      page(
        [{ ...run(id, "fail"), ended_at: at(3) }],
        [
          ...started(id, "check", "check_result", 1, 1),
          ev(id, "error", {
            phase_id: `${id}_01_check_result`,
            phase_name: "check_result",
            message: "Fixture rejected the result",
            t: 2,
          }),
          ...ended(id, "check", "check_result", 1, "fail", 3),
        ],
      ),
    );
    const wrapper = mount(RunSequencePanel, { props: { controller } });
    expect(
      wrapper
        .find('.sd-titles-top [data-participant="phase"]')
        .attributes("data-status"),
    ).toBe("fail");
    expect(wrapper.findAll('.sd-message[data-status="fail"]')).toHaveLength(1);
    await wrapper
      .get('.sd-message[data-status="fail"] button')
      .trigger("click");
    const detail = wrapper
      .get('[data-field="popup"] .adwdbg-failure-detail')
      .text();
    for (const field of [
      at(2),
      id,
      "adw_debug_pilot",
      "check_result",
      "Fixture rejected the result",
    ]) {
      expect(detail).toContain(field);
    }
    wrapper.unmount();
  });

  it.each([true, false])(
    "keeps a historical run-level failure selected (recorded reason: %s)",
    async (recorded) => {
      const id = "historical";
      const { source, controller } = embedded(id);
      const terminal = {
        ...run(id, recorded ? "success" : "fail"),
        ended_at: at(3),
      };
      const wrapper = mount(RunSequencePanel, { props: { controller } });
      source.push(
        page(
          [terminal],
          [
            ...started(id, "saved", "saved_result", 1, 1),
            ...ended(id, "saved", "saved_result", 1, "pass", 2),
          ],
        ),
      );
      source.push(
        page(
          [
            {
              ...terminal,
              ...(recorded && {
                failure: {
                  recorded_at: at(3),
                  detail: "Fixture task rejected",
                  agent: "fixture-agent",
                },
              }),
            },
            run("new-live", "running", 4),
          ],
          [],
        ),
      );
      await wrapper.vm.$nextTick();
      const marker = wrapper.get('.sd-titles-top [data-participant="runner"]');
      expect(marker.attributes("data-status")).toBe("fail");
      expect(marker.text()).toContain("Run failed");
      expect(
        wrapper
          .get('.sd-titles-top [data-participant="phase"]')
          .attributes("data-status"),
      ).toBe("pass");
      expect(wrapper.findAll('.sd-message[data-status="fail"]')).toHaveLength(
        0,
      );
      await marker.trigger("click");
      const detail = wrapper
        .get('[data-field="popup"] .adwdbg-failure-detail')
        .text();
      expect(detail).toContain(id);
      expect(detail).toContain(at(3));
      expect(detail).toContain(
        recorded
          ? "Fixture task rejected"
          : "No run failure reason was recorded.",
      );
      if (recorded) expect(detail).toContain("fixture-agent");
      source.push(page([run("newer-live", "running", 5)], []));
      await wrapper.vm.$nextTick();
      expect(
        wrapper.get('[data-field="popup"] .adwdbg-failure-detail').text(),
      ).toBe(detail);
      wrapper.unmount();
    },
  );

  it("shows a clickable run failure before any phase starts", async () => {
    const { source, controller } = embedded("empty-failure");
    source.push(
      page(
        [run("empty-failure", "fail")],
        [
          ev("empty-failure", "error", {
            message: "Fixture startup failed",
            t: 2,
          }),
        ],
      ),
    );
    const wrapper = mount(RunSequencePanel, { props: { controller } });
    await wrapper
      .get('.sd-titles-top [data-participant="runner"][data-status="fail"]')
      .trigger("click");
    expect(wrapper.get(".adwdbg-failure-detail").text()).toContain(
      "Fixture startup failed",
    );
    wrapper.unmount();
  });

  it("polls a feed url that already has a query with &after=", async () => {
    const http = new ScriptedHttp([
      page([run("r1")], constructed("r1", "a", "a"), { bootstrap: true }),
      page([run("r1")], []),
    ]);
    const timer = new FakeTimer();
    const feed = new PollingEventSource(http, timer, {
      url: "/api/adw-sequence?run=r1",
      activeMs: 500,
      idleMs: 5000,
      retryStepMs: 1000,
      retryMaxMs: 5000,
      isActive: () => true,
    });
    feed.subscribe({ onPage: () => {}, onConnection: () => {} });
    feed.start();
    await new Promise((resolve) => setTimeout(resolve, 0));
    timer.fire();
    await new Promise((resolve) => setTimeout(resolve, 0));
    expect(http.urls[1]).toMatch(/^\/api\/adw-sequence\?run=r1&after=\d+$/);
    feed.stop();
  });
});
