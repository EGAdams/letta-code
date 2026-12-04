// Composition root for the Live ADW Sequence Debugger. The only file that names
// a concrete class. Loaded by its own <script type="module"> tag, the same way
// terminal-page.js is, and mounts directly above the existing #terminal-stream.
import { type App, createApp } from "vue";
// @ts-expect-error -- plain JavaScript, shared with the dashboard page; one socket per page
import { dashboardLive } from "../../js/implementation/dashboard-live.js";
import { DebuggerController } from "./controller";
import { NewestRunPolicy } from "./domain/run-selection";
import { ProgressTimeoutStallPolicy } from "./domain/stall-policy";
import {
  DomLegacyTerminal,
  FetchJson,
  LocalStorageClearStore,
  ServerAlignedClock,
  WindowTimer,
} from "./infra/browser";
import { PollingEventSource } from "./infra/polling-event-source";
import { LastGoodDiagramRenderer } from "./infra/safe-renderer";
import { PollingSupervisorSource } from "./infra/supervisor-source";
import DebuggerPanel from "./ui/DebuggerPanel.vue";

export interface MountedDebugger {
  controller: DebuggerController;
  unmount(): void;
}

export function mountAdwDebugger(
  doc: Document = document,
): MountedDebugger | null {
  const view = doc.getElementById("terminal");
  const stream = doc.getElementById("terminal-stream");
  const toolbar = view?.querySelector(".terminal-toolbar") ?? stream;
  if (!view || !stream || !toolbar || doc.getElementById("adw-debugger-root"))
    return null;

  const host = doc.createElement("div");
  host.id = "adw-debugger-root";
  toolbar.parentNode!.insertBefore(host, toolbar);

  const timer = new WindowTimer();
  const live = dashboardLive(window);
  const source = new PollingEventSource(new FetchJson(), timer, {
    url: "/api/adw-debugger/feed",
    activeMs: 500,
    idleMs: 5000,
    retryStepMs: 1000,
    retryMaxMs: 5000,
    isActive: () =>
      view.classList.contains("active") && doc.visibilityState !== "hidden",
    isPushed: () => live.covers("adws"),
    pushedMs: 30000,
  });
  const inSight = () =>
    view.classList.contains("active") && doc.visibilityState !== "hidden";
  const supervisor = new PollingSupervisorSource(new FetchJson(), timer, {
    url: "/api/live-activity",
    activeMs: 3000,
    idleMs: 15000,
    retryStepMs: 2000,
    retryMaxMs: 15000,
    isActive: inSight,
    isPushed: () => live.covers("supervisor"),
    pushedMs: 30000,
  });
  const controller = new DebuggerController({
    source,
    selection: new NewestRunPolicy(),
    stall: new ProgressTimeoutStallPolicy(),
    renderer: new LastGoodDiagramRenderer(),
    cleared: new LocalStorageClearStore(),
    legacy: new DomLegacyTerminal(stream),
    clock: new ServerAlignedClock(),
    timer,
    supervisor,
    machines: ["", "SQMC", "BATI", "R46", "DAD"],
  });
  const app: App = createApp(DebuggerPanel, { controller });
  app.mount(host);
  controller.start();
  const unfollow = live.on("adws", () => source.wake());
  const unfollowSupervisor = live.on("supervisor", () => supervisor.pushed());

  // Out of sight the feed is read every 5 s; the moment the tab is opened, read it now.
  const wake = () => controller.wake();
  const watcher = new MutationObserver(wake);
  watcher.observe(view, { attributes: true, attributeFilter: ["class"] });
  doc.addEventListener("visibilitychange", wake);
  return {
    controller,
    unmount() {
      unfollow();
      unfollowSupervisor();
      watcher.disconnect();
      doc.removeEventListener("visibilitychange", wake);
      controller.dispose();
      app.unmount();
      host.remove();
    },
  };
}

(window as unknown as { adwDebugger?: MountedDebugger | null }).adwDebugger =
  mountAdwDebugger();
