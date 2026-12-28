// main-nav.js — the top-level sidebar and the System Status sub-nav.
//
// Most main-nav targets are a plain view switch; the sections that open a sub-nav
// (Status, Agent Management, Project Plans, Agent Blocks, Process Flows,
// ROL Finance, EG Finances, Debugger) hide the main nav and hand off to that section's own
// landing.

export function bindMainNav({
  doc,
  nav,
  viewNav,
  AM,
  SM,
  SVC,
  SSHM,
  MS,
  PCM,
  WI,
  ABP,
  PRN,
  WKR,
  WOK,
  AGP,
  EGF,
  statusHome,
}) {
  const agentBlocksFrame = doc.getElementById("agent-block-frame");
  let agentBlocksNavObserver = null;

  // The Agent Blocks documentation is same-origin behind /agent-block/. In
  // embedded mode its own fixed sidebar is hidden; mirror its current flat
  // drill-down level into the dashboard sidebar so navigation never bleeds
  // into the content pane.
  const syncAgentBlocksNav = () => {
    const sourceNav = agentBlocksFrame?.contentDocument?.getElementById("nav");
    if (!sourceNav || typeof doc.createElement !== "function") return;
    const sourceHasBack = !!sourceNav.querySelector("a.back");
    doc
      .getElementById("btn-back-agent-blocks")
      ?.classList.toggle("hidden", sourceHasBack);
    nav.agentBlocks.querySelectorAll(".agent-block-spa-tab").forEach((tab) => {
      tab.remove();
    });
    sourceNav.querySelectorAll("a").forEach((sourceLink) => {
      const tab = doc.createElement("button");
      tab.type = "button";
      tab.className = "tab agent-block-spa-tab";
      tab.textContent = sourceLink.textContent;
      if (sourceLink.classList.contains("active")) tab.classList.add("active");
      if (sourceLink.classList.contains("back")) tab.classList.add("back-tab");
      if (sourceLink.classList.contains("has-children")) {
        tab.classList.add("has-children");
      }
      tab.addEventListener("click", () => sourceLink.click());
      nav.agentBlocks.appendChild(tab);
    });
  };

  const connectAgentBlocksNav = () => {
    agentBlocksNavObserver?.disconnect();
    syncAgentBlocksNav();
    const sourceNav = agentBlocksFrame?.contentDocument?.getElementById("nav");
    if (!sourceNav || typeof MutationObserver === "undefined") return;
    agentBlocksNavObserver = new MutationObserver(syncAgentBlocksNav);
    agentBlocksNavObserver.observe(sourceNav, {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: ["class"],
    });
  };

  agentBlocksFrame?.addEventListener("load", connectAgentBlocksNav);
  connectAgentBlocksNav();

  // Open a sub-nav: hide the parent nav, show the child, select `target`.
  const openSubNav = (parentNav, childNav, selector, target) => {
    parentNav.classList.add("hidden");
    childNav.classList.remove("hidden");
    const tab = childNav.querySelector(`${selector}[data-target="${target}"]`);
    if (tab) viewNav.setActive(childNav, `${selector}[data-target]`, tab);
    viewNav.activateView(target);
  };

  nav.main.querySelectorAll('[data-nav="main"][data-target]').forEach((tab) => {
    tab.addEventListener("click", () => {
      const target = tab.dataset.target;
      if (!target) return;
      WKR?.stop?.();

      if (target === "status") {
        nav.main.classList.add("hidden");
        nav.status.classList.remove("hidden");
        viewNav.clearActive(nav.status, '[data-nav="status"][data-target]');
        viewNav.activateView("status-home");
        // The landing panel is a live check, not static copy: run it on open.
        statusHome?.open();
        return;
      }

      if (target === "agent-management") {
        nav.main.classList.add("hidden");
        nav.agents.classList.remove("hidden");
        AM.showAgentsHome();
        return;
      }

      if (target === "project-plans") {
        openSubNav(
          nav.main,
          nav.plans,
          '[data-nav="plans"]',
          "plans-self-evolving",
        );
        return;
      }

      if (target === "agent-progress") {
        viewNav.setActive(nav.main, '[data-nav="main"][data-target]', tab);
        viewNav.activateView(target);
        AGP?.open();
        return;
      }

      if (target === "working-on") {
        viewNav.setActive(nav.main, '[data-nav="main"][data-target]', tab);
        viewNav.activateView(target);
        WOK?.open();
        return;
      }

      if (target === "agent-block") {
        nav.main.classList.add("hidden");
        nav.agentBlocks.classList.remove("hidden");
        viewNav.activateView(target);
        return;
      }

      if (target === "plans-process-flows") {
        openSubNav(
          nav.plans,
          nav.processFlows,
          '[data-nav="process-flows"]',
          "plans-report-flow",
        );
        return;
      }

      if (target === "rol-finance") {
        openSubNav(
          nav.main,
          nav.rolFinance,
          '[data-nav="rol-finance"]',
          "rol-finance-plan",
        );
        return;
      }

      if (target === "eg-finance" && nav.egFinance && EGF) {
        nav.main.classList.add("hidden");
        nav.egFinance.classList.remove("hidden");
        void EGF.open();
        return;
      }

      if (target === "debugger" && nav.debugger) {
        openSubNav(
          nav.main,
          nav.debugger,
          '[data-nav="debugger"]',
          "debugger-adw-parent",
        );
        return;
      }

      viewNav.setActive(nav.main, '[data-nav="main"][data-target]', tab);
      viewNav.activateView(target);
    });
  });

  nav.status
    .querySelectorAll('[data-nav="status"][data-target]')
    .forEach((tab) => {
      tab.addEventListener("click", () => {
        const target = tab.dataset.target;
        if (target !== "worker-activity" && target !== "poll-settings")
          WKR?.stop?.();
        viewNav.setActive(nav.status, '[data-nav="status"][data-target]', tab);

        if (target === "service-management") {
          SVC.open();
          return;
        }

        if (target === "server-management") {
          nav.status.classList.add("hidden");
          nav.servers.classList.remove("hidden");
          SM.showServersHome();
          return;
        }

        if (target === "ssh-connections") {
          nav.status.classList.add("hidden");
          nav.ssh.classList.remove("hidden");
          SSHM.showConnectionsHome();
          return;
        }

        if (target === "model-stats" && nav.modelStats) {
          nav.status.classList.add("hidden");
          nav.modelStats.classList.remove("hidden");
          viewNav.activateView("model-stats");
          MS.open();
          return;
        }

        if (target === "pc-monitor" && nav.pcMonitor) {
          nav.status.classList.add("hidden");
          nav.pcMonitor.classList.remove("hidden");
          viewNav.activateView("pc-monitor");
          PCM.open();
          return;
        }

        if (target === "wsl-interop") {
          viewNav.activateView("wsl-interop");
          WI.open();
        }

        if (target === "poll-settings") {
          viewNav.activateView("poll-settings");
          ABP?.open();
        }

        if (target === "printer") {
          viewNav.activateView("printer");
          PRN?.open();
        }

        if (target === "worker-activity") {
          viewNav.activateView("worker-activity");
          WKR?.open();
        }
      });
    });

  const backStatus = doc.getElementById("btn-back");
  backStatus?.addEventListener("click", () => {
    WKR?.stop?.();
    viewNav.returnToHome(nav.status);
  });

  // Debugger sub-nav (ADW Parent / ADW Child / ADW Agent): plain view
  // switches, no polling or ADW dispatch of their own yet.
  nav.debugger
    ?.querySelectorAll('[data-nav="debugger"][data-target]')
    .forEach((tab) => {
      tab.addEventListener("click", () => {
        viewNav.setActive(
          nav.debugger,
          '[data-nav="debugger"][data-target]',
          tab,
        );
        viewNav.activateView(tab.dataset.target);
      });
    });

  const backAgentBlocks = doc.getElementById("btn-back-agent-blocks");
  backAgentBlocks?.addEventListener("click", () =>
    viewNav.returnToHome(nav.agentBlocks),
  );

  const backDebugger = doc.getElementById("btn-back-debugger");
  backDebugger?.addEventListener("click", () =>
    viewNav.returnToHome(nav.debugger),
  );
}
