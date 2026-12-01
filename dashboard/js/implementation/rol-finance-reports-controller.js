import { buildCategoryPickerHeadingHtml } from "../abstract/expense-edit.interface.js";
import { TextUtils } from "../abstract/text-utils.js";
import { describePipelineStage } from "./document-pipeline-controller.js";

/**
 * The months-level tabs that each open one view of their own (Recent Report,
 * the per-scanner tabs, ADW Generated) — hidden together while a month is
 * open, and deactivated together whenever another tab takes over.
 */
const VIEW_TABS =
  ".tab[data-recent-report], .tab[data-recent-transactions], .tab[data-recently-stored], .tab[data-scanner], .tab[data-adw-generated]";

/**
 * @typedef {Object} RolFinanceReport
 * @property {string} key - Stable id, e.g. "bank-5938-pdf1".
 * @property {string} label - Tab label, e.g. "Bank 5938 PDF 1".
 * @property {boolean} exists - Whether report.html exists on disk.
 * @property {"pass"|"review"|"fail"|null} status - null for the synthetic
 *   receipt-only row, which carries no verification status of its own.
 * @property {string} url - report.html URL (or the receipt-only API URL).
 * @property {{badge?: string, summary?: string, issues?: Array<{section:
 *   string, status: string, text: string}>, recommended_action?: string}}
 *   [attention_detail] - Present only when status is "review" or "fail"
 *   (see RolFinanceReportsController.needsAttention); server-extracted from
 *   report.html's hero badge / summary-box / failing verification sections.
 * @property {number} [receipt_count] - Only on the receipt-only row.
 */

/**
 * RolFinanceReportsController — builds the Project Plans → ROL Finance →
 * Reports tabs. The reports are grouped by month/year: a row of "month tabs"
 * (January 2025, February 2025, …) is injected once, and selecting a month
 * fetches that month's report list (cached per month) and (re)builds one
 * report tab + one <section> per document below it.
 *
 * Each document section contains:
 *   1. A reprocess bar (button + inline status) so the user can re-run the
 *      full Mazda intake pipeline on the underlying source document at any time.
 *   2. An iframe loading the report.html. A "pass" report is collapsed to
 *      the Verified Transactions card via showOnlyVerifiedTransactions on
 *      load; a "review"/"fail" report is left full — see
 *      RolFinanceReportsController.needsAttention — because that's where the
 *      human-facing explanation of what's blocking it actually lives.
 *
 * The controller polls expense events and the intake-state token every 15 s
 * (when polling is enabled by injecting setInterval / clearInterval). Open
 * report iframes reload when either persisted intake progress changes or Mazda
 * stores an expense, so Last Scan / Recent Report shows in-flight work too.
 *
 * Programs to interfaces, not implementations:
 *   - HttpClient (http) — all network calls go through http.getJSON / postJSON.
 *   - Timer strategy (setInterval / clearInterval) — injected; null disables polling.
 *   - Document factory (doc) — all DOM creation goes through doc.createElement.
 *   - View callbacks (activateView, setActiveTab) — injected by the boot file.
 */
export class RolFinanceReportsController {
  constructor({
    http,
    nav,
    viewsContainer,
    doc = globalThis.document,
    activateView = () => {},
    setActiveTab = () => {},
    endpoint = "/api/rol-finance-reports",
    reprocessEndpoint = "/api/reprocess-report",
    expenseEventsEndpoint = "/api/expense-stored-events",
    intakeStateEndpoint = "/api/intake-state",
    monthStatusEndpoint = "/api/rol-finance-month-status",
    recentScansEndpoint = "/api/rol-finance-recent-scans",
    categoriesEndpoint = "/api/rol-finance-categories",
    recategorizeEndpoint = "/api/recategorize-expense",
    receiptLookupEndpoint = "/api/receipt-lookup",
    recentScansLimit = 5,
    recentReportUrl = "/recent_report.html",
    recentTransactionsUrl = "/adw_generated/recent_transactions.html",
    recentlyStoredUrl = "/recently_stored.html",
    adwGeneratedUrl = "/adw_generated/index.html",
    scannerReportUrl = "/scanner_report.html",
    scanners = [
      { key: "window", label: "Window Scanner" },
      { key: "freezer", label: "Freezer Scanner" },
    ],
    mazdaAgentId = "agent-6b536cf4-ec88-4290-b595-fed21d14bd8e",
    months = [
      { key: "jan-2025", label: "January 2025" },
      { key: "feb-2025", label: "February 2025" },
      { key: "mar-2025", label: "March 2025" },
      { key: "apr-2025", label: "April 2025" },
      { key: "may-2025", label: "May 2025" },
      { key: "jun-2025", label: "June 2025" },
      { key: "jul-2025", label: "July 2025" },
      { key: "aug-2025", label: "August 2025" },
      { key: "sep-2025", label: "September 2025" },
      { key: "oct-2025", label: "October 2025" },
      { key: "nov-2025", label: "November 2025" },
      { key: "dec-2025", label: "December 2025" },
    ],
    setInterval: _setInterval = null,
    clearInterval: _clearInterval = null,
    openUrl = (url) => globalThis.open?.(url, "_blank", "noopener,noreferrer"),
  }) {
    if (!http || !nav || !viewsContainer) {
      throw new Error(
        "RolFinanceReportsController requires { http, nav, viewsContainer }",
      );
    }
    this._http = http;
    this._nav = nav;
    this._viewsContainer = viewsContainer;
    this._doc = doc;
    this._activateView = activateView;
    this._setActiveTab = setActiveTab;
    this._endpoint = endpoint;
    this._reprocessEndpoint = reprocessEndpoint;
    this._expenseEventsEndpoint = expenseEventsEndpoint;
    this._intakeStateEndpoint = intakeStateEndpoint;
    this._monthStatusEndpoint = monthStatusEndpoint;
    this._recentScansEndpoint = recentScansEndpoint;
    this._categoriesEndpoint = categoriesEndpoint;
    this._recategorizeEndpoint = recategorizeEndpoint;
    this._receiptLookupEndpoint = receiptLookupEndpoint;
    this._recentScansLimit = recentScansLimit;
    this._recentReportUrl = recentReportUrl;
    this._recentTransactionsUrl = recentTransactionsUrl;
    this._recentlyStoredUrl = recentlyStoredUrl;
    this._adwGeneratedUrl = adwGeneratedUrl;
    this._scannerReportUrl = scannerReportUrl;
    this._scanners = scanners;
    this._mazdaAgentId = mazdaAgentId;
    this._openUrl = openUrl;
    this._months = months;
    this._setInterval = _setInterval;
    this._clearInterval = _clearInterval;
    this._monthsBuilt = false;
    this._activeMonthKey = null;
    this._reportsByMonth = new Map();
    this._recentPanel = null;
    this._pickerDialog = null;
    this._categories = null;
    this._activeCard = null;
    this.reports = null;
    this._pollTimer = null;
    this._lastEventTs = 0;
    this._lastIntakeToken = null;
  }

  /**
   * Inject the Back-to-months + Recent Report + month tabs (once), then land
   * on the Recent Report view — the Verified Transactions of the most recently
   * processed document. Months are a navigation level of their own: no
   * document tabs are shown until a month is tapped (openMonth), and the
   * injected Back tab (hidden here) returns from a month's documents to this
   * months-only level.
   */
  async openReports() {
    if (!this._monthsBuilt) {
      this.buildMonthsBackTab();
      this.buildRecentReportTab();
      this.buildRecentTransactionsTab();
      this.buildRecentlyStoredTab();
      this.buildScannerTabs();
      this.buildAdwGeneratedTab();
      this.buildMonthTabs();
      this._monthsBuilt = true;
    }
    this.openRecentReport();
    this.startPolling();
  }

  /**
   * Inject the "Back" tab (once, hidden) that leads from a month's document
   * list back to the months-only level. It sits ahead of the Recent Report +
   * month tabs and only becomes visible while a month is open.
   */
  buildMonthsBackTab() {
    const tab = this._doc.createElement("button");
    tab.type = "button";
    tab.className = "tab back-tab months-back-tab hidden";
    tab.dataset.monthsBack = "1";
    tab.textContent = "Back";
    tab.addEventListener("click", () => this.backToMonths());
    this._nav.appendChild(tab);
  }

  /**
   * Enter the month-detail level: only this month's document tabs (plus the
   * injected Back tab) are visible. The months, Recent Report, and the static
   * back-to-ROL-Finance tab hide until backToMonths().
   */
  _enterMonthDetail() {
    this._nav.querySelectorAll(`${VIEW_TABS}, .tab.month-tab`).forEach((t) => {
      t.classList.add("hidden");
    });
    this._nav.querySelectorAll(".tab[data-months-back]").forEach((t) => {
      t.classList.remove("hidden");
    });
    const staticBack = this._nav.querySelector("#btn-back-rol-finance-reports");
    if (staticBack) staticBack.classList.add("hidden");
  }

  /**
   * Leave the month-detail level: drop the document tabs and show just the
   * months (plus Recent Report) again, landing back on the Recent Report view.
   */
  backToMonths() {
    this._nav.querySelectorAll(".tab[data-report-key]").forEach((t) => {
      t.remove();
    });
    this._nav.querySelectorAll(".tab[data-months-back]").forEach((t) => {
      t.classList.add("hidden");
    });
    this._nav.querySelectorAll(`${VIEW_TABS}, .tab.month-tab`).forEach((t) => {
      t.classList.remove("hidden");
      t.classList.remove("active");
    });
    const staticBack = this._nav.querySelector("#btn-back-rol-finance-reports");
    if (staticBack) staticBack.classList.remove("hidden");
    this._activeMonthKey = null;
    this._viewsContainer.innerHTML = "";
    this.openRecentReport();
    // Re-scope New Records / month colors to "all months" (fire-and-forget).
    this.refreshStatus();
  }

  /** Inject the "Recent Report" tab (once), ahead of the month tabs. */
  buildRecentReportTab() {
    const tab = this._doc.createElement("button");
    tab.type = "button";
    tab.className = "tab recent-report-tab";
    tab.dataset.recentReport = "1";
    tab.textContent = "Recent Report";
    this._nav.appendChild(tab);
  }

  /** Inject the "Recent Transactions" tab (once), right after Recent Report. */
  buildRecentTransactionsTab() {
    const tab = this._doc.createElement("button");
    tab.type = "button";
    tab.className = "tab recent-transactions-tab";
    tab.dataset.recentTransactions = "1";
    tab.textContent = "Recent Transactions";
    this._nav.appendChild(tab);
  }

  /** Inject the "Recently Stored" tab (once), right after Recent Transactions. */
  buildRecentlyStoredTab() {
    const tab = this._doc.createElement("button");
    tab.type = "button";
    tab.className = "tab recently-stored-tab";
    tab.dataset.recentlyStored = "1";
    tab.textContent = "Recently Stored";
    this._nav.appendChild(tab);
  }

  /**
   * Open the Recently Stored view: an iframe over /recently_stored.html -- every expense a Recent
   * Transactions run stored, in the same Verified Transactions table and category picker as Recent
   * Report, so a person can check each one and mark it verified. Collapsed to that table on load and
   * rebuilt on every open.
   */
  openRecentlyStored() {
    this._activateViewTab(".tab[data-recently-stored]");

    const stale = this._viewsContainer.querySelector(
      "#rol-finance-report-recently-stored",
    );
    if (stale) stale.remove();
    const view = this._doc.createElement("section");
    view.id = "rol-finance-report-recently-stored";
    view.className = "view";
    view.insertAdjacentHTML(
      "beforeend",
      `<iframe class="plan-frame" src="${TextUtils.esc(this._recentlyStoredUrl)}"></iframe>`,
    );
    const iframe = view.querySelector("iframe");
    if (iframe) {
      iframe.addEventListener("load", () =>
        this.showOnlyVerifiedTransactions(iframe),
      );
    }
    this._viewsContainer.appendChild(view);
    this._activateView("rol-finance-report-recently-stored");
  }

  /**
   * Open the Recent Transactions view: an iframe over the page the
   * adw_interface_recent_transactions.py ADW writes into ADW Generated -- the
   * debits Cashy read off a bank's activity page and took through Mazda's
   * statement store, tagged with the organization they went to. Shown whole
   * (it is a list, not a statement report) and rebuilt on every open so a run
   * since the last visit is what appears.
   */
  openRecentTransactions() {
    this._activateViewTab(".tab[data-recent-transactions]");

    const stale = this._viewsContainer.querySelector(
      "#rol-finance-report-recent-transactions",
    );
    if (stale) stale.remove();
    const view = this._doc.createElement("section");
    view.id = "rol-finance-report-recent-transactions";
    view.className = "view";
    view.insertAdjacentHTML(
      "beforeend",
      `<iframe class="plan-frame" src="${TextUtils.esc(this._recentTransactionsUrl)}"></iframe>`,
    );
    this._viewsContainer.appendChild(view);
    this._activateView("rol-finance-report-recent-transactions");
  }

  /**
   * Inject one tab per physical scanner (once), after Recent Report. Each
   * shows that scanner's OWN last scanned document — Recent Report shows the
   * last processed document of any kind, which isn't enough when both
   * scanners run at the same time.
   */
  buildScannerTabs() {
    for (const s of this._scanners) {
      const tab = this._doc.createElement("button");
      tab.type = "button";
      tab.className = "tab scanner-report-tab";
      tab.dataset.scanner = s.key;
      tab.textContent = s.label;
      this._nav.appendChild(tab);
    }
  }

  /**
   * Open one scanner's view: an iframe over /scanner_report.html?scanner=<key>
   * — the server renders the Verified Transactions of the last document
   * scanned on that specific scanner (same synthetic intake page + category
   * picker as Recent Report). Rebuilt on every open so the server re-resolves
   * the scanner's latest scan.
   */
  openScannerReport(key) {
    this._activateViewTab(`.tab[data-scanner="${key}"]`);

    const viewId = `rol-finance-report-scanner-${key}`;
    const stale = this._viewsContainer.querySelector(`#${viewId}`);
    if (stale) stale.remove();
    const view = this._doc.createElement("section");
    view.id = viewId;
    view.className = "view";
    const src = `${this._scannerReportUrl}?scanner=${encodeURIComponent(key)}`;
    view.insertAdjacentHTML(
      "beforeend",
      `<iframe class="plan-frame" src="${TextUtils.esc(src)}"></iframe>`,
    );
    const iframe = view.querySelector("iframe");
    if (iframe) {
      iframe.addEventListener("load", () =>
        this.showOnlyVerifiedTransactions(iframe),
      );
    }
    this._viewsContainer.appendChild(view);
    this._activateView(viewId);
  }

  /**
   * Load the same per-scanner report into an iframe owned by another dashboard
   * navigation page. This keeps convenience aliases in sync with the Reports
   * tabs, including their Verified Transactions-only presentation.
   */
  loadScannerReportInto(iframe, key) {
    if (!iframe) return;
    if (!iframe.dataset.scannerReportBound) {
      iframe.addEventListener("load", () =>
        this.showOnlyVerifiedTransactions(iframe),
      );
      iframe.dataset.scannerReportBound = "1";
    }
    iframe.src = `${this._scannerReportUrl}?scanner=${encodeURIComponent(key)}`;
  }

  /**
   * Open the Recent Report view: an iframe over /recent_report.html — the
   * server dynamically serves whichever report.html belongs to the most
   * recently processed document — collapsed to its Verified Transactions card
   * on load. The report's own Set Category dialog rides along (same-origin
   * iframe), so recategorizing works exactly as on a month's document tab.
   * The view is rebuilt on every open: openMonth wipes the views container,
   * and a fresh iframe makes the server re-resolve "most recent".
   */
  openRecentReport() {
    this._activateViewTab(".tab[data-recent-report]");

    const stale = this._viewsContainer.querySelector(
      "#rol-finance-report-recent",
    );
    if (stale) stale.remove();
    const view = this._doc.createElement("section");
    view.id = "rol-finance-report-recent";
    view.className = "view";
    view.insertAdjacentHTML(
      "beforeend",
      `<iframe class="plan-frame" src="${TextUtils.esc(this._recentReportUrl)}"></iframe>`,
    );
    const iframe = view.querySelector("iframe");
    if (iframe) {
      iframe.addEventListener("load", () =>
        this.showOnlyVerifiedTransactions(iframe),
      );
    }
    this._viewsContainer.appendChild(view);
    this._activateView("rol-finance-report-recent");
  }

  /**
   * Inject the "ADW Generated" tab (once), after the scanner tabs: the list
   * of pages agent_blocks' ADWs have written, newest first.
   */
  buildAdwGeneratedTab() {
    const tab = this._doc.createElement("button");
    tab.type = "button";
    tab.className = "tab adw-generated-tab";
    tab.dataset.adwGenerated = "1";
    tab.textContent = "ADW Generated";
    this._nav.appendChild(tab);
  }

  /**
   * Open the ADW Generated view: an iframe over the index.html the ADW keeps
   * beside its pages (served from /adw_generated/). Shown whole — it's a
   * list of links, not a statement report — and rebuilt on every open so a
   * page written since the last visit is on top.
   */
  openAdwGenerated() {
    this._activateViewTab(".tab[data-adw-generated]");

    const stale = this._viewsContainer.querySelector(
      "#rol-finance-report-adw-generated",
    );
    if (stale) stale.remove();
    const view = this._doc.createElement("section");
    view.id = "rol-finance-report-adw-generated";
    view.className = "view";
    view.insertAdjacentHTML(
      "beforeend",
      `<iframe class="plan-frame" src="${TextUtils.esc(this._adwGeneratedUrl)}"></iframe>`,
    );
    this._viewsContainer.appendChild(view);
    this._activateView("rol-finance-report-adw-generated");
  }

  /** Make `selector` the only active tab among the month, document and view tabs. */
  _activateViewTab(selector) {
    this._nav
      .querySelectorAll(
        `.tab[data-month-key], .tab[data-report-key], ${VIEW_TABS}`,
      )
      .forEach((t) => {
        t.classList.remove("active");
      });
    this._nav.querySelectorAll(selector).forEach((t) => {
      t.classList.add("active");
    });
  }

  /**
   * Refresh the two live signals that sit on top of the static reports:
   *  - month-tab green/yellow completion status, and
   *  - the "recently scanned" viewing area (up to N still-uncategorized rows).
   * Safe to call on a poll: each half fails closed (leaves the last state) so a
   * transient DB/endpoint hiccup never blanks the UI.
   */
  async refreshStatus() {
    await Promise.all([this._refreshMonthStatus(), this._refreshRecentScans()]);
  }

  /**
   * Color each month tab from /api/rol-finance-month-status: red if any of
   * its report.html cards is missing or fails verification (outranks the
   * signal below), else yellow if its most-recently-scanned expense is
   * still uncategorized, else green (caught up).
   */
  async _refreshMonthStatus() {
    let data;
    try {
      data = await this._http.getJSON(this._monthStatusEndpoint);
    } catch {
      return; // keep prior colors on a transient failure
    }
    // The endpoint fails soft (HTTP 200 + {error}) on a DB hiccup, so a throw is
    // not the only failure signal — treat a missing/error payload as "keep prior
    // colors" too, rather than stripping every tab's status.
    if (!data || data.error || !Array.isArray(data.months)) return;
    const byKey = new Map(data.months.map((m) => [m.month_key, m]));
    this._nav.querySelectorAll(".tab.month-tab").forEach((t) => {
      const m = byKey.get(t.dataset.monthKey);
      t.classList.remove("status-green", "status-yellow", "report-missing");
      if (!m) return;
      if (m.status === "red") {
        t.classList.add("report-missing");
        t.title = `${m.broken_report_label || "A report"} needs attention`;
        return;
      }
      t.classList.add(m.status === "yellow" ? "status-yellow" : "status-green");
      t.title =
        m.status === "yellow"
          ? `${m.uncategorized_count || 0} expense(s) need a category`
          : "All scanned expenses categorized";
    });
  }

  /**
   * Render the "New Records" viewing area from /api/rol-finance-recent-scans.
   * The endpoint returns only up to N still-uncategorized rows (newest first),
   * so as each is categorized it drops out and the next backfills. Each card
   * carries the data the Set Category dialog needs and opens that dialog on
   * click (NOT a full report page) — see _openPicker.
   */
  async _refreshRecentScans() {
    const panel = this._ensureRecentPanel();
    let data;
    try {
      const month = this._activeMonthKey
        ? `&month=${encodeURIComponent(this._activeMonthKey)}`
        : "";
      data = await this._http.getJSON(
        `${this._recentScansEndpoint}?limit=${this._recentScansLimit}${month}`,
      );
    } catch {
      return; // keep prior contents on a transient failure
    }
    // Fail soft like month-status: a missing/error payload keeps the prior
    // cards rather than falsely rendering "all caught up" on a DB hiccup.
    if (!data || data.error || !Array.isArray(data.rows)) return;
    const rows = data.rows;
    const total = data.queue_total || 0;
    const catClass = (cat) => {
      if (!cat) return "cat-uncategorized";
      return (
        "cat-" +
        cat
          .toLowerCase()
          .replace(/,\s*/g, "-")
          .replace(/[\s/]+/g, "-")
          .replace(/[^a-z0-9-]/g, "")
      );
    };
    const body = rows.length
      ? rows
          .map((r) => {
            const cls =
              catClass(r.reporting_category) +
              (r.receipt_present ? " has-receipt" : "");
            return (
              `<tr class="${cls}" role="button" tabindex="0"` +
              ` title="Click to set a category or ask Mazda"` +
              ` data-expense-id="${TextUtils.esc(String(r.id))}"` +
              ` data-vendor-key="${TextUtils.esc(r.vendor_key || "")}"` +
              ` data-description="${TextUtils.esc(r.description || r.vendor_key || r.id_light || "—")}"` +
              ` data-signed-amount="${TextUtils.esc(r.amount || "")}"` +
              ` data-date="${TextUtils.esc(r.expense_date || "")}"` +
              ` data-reporting-category="${TextUtils.esc(r.reporting_category || "Uncategorized")}"` +
              ` data-reason="${TextUtils.esc(r.reason || "")}"` +
              ` data-map-link="${TextUtils.esc(r.map_link || "")}"` +
              ` data-receipt-present="${r.receipt_present ? "1" : "0"}">` +
              `<td>${TextUtils.esc(r.expense_date || "")}</td>` +
              `<td>${TextUtils.esc(r.description || r.vendor_key || r.id_light || "—")}</td>` +
              `<td style="text-align:right">$${TextUtils.esc(r.amount || "")}</td>` +
              `<td>${TextUtils.esc(r.reporting_category || "Uncategorized")}</td>` +
              `</tr>`
            );
          })
          .join("")
      : "";
    panel.innerHTML =
      `<h3 class="rol-recent-title">New Records${total ? ` — ${total} waiting` : ""}</h3>` +
      (rows.length
        ? `<table class="rol-recent-table"><thead><tr>` +
          `<th>Date</th><th>Description</th><th>Amount</th><th>Category</th>` +
          `</tr></thead><tbody>${body}</tbody></table>`
        : `<p class="rol-recent-empty">Nothing waiting — all scanned receipts are categorized.</p>`);
    this._renderOverviewAttention(rows, total);
  }

  /**
   * Put the reason for a yellow month directly on its Document Status page.
   * Statement audits and expense categorization are independent signals: all
   * document rows can legitimately be green while an uncategorized expense
   * keeps the month tab yellow. Showing the live queue here prevents that
   * accurate-but-confusing all-green presentation.
   */
  _renderOverviewAttention(rows, total) {
    const overview = this._viewsContainer.querySelector(
      "#rol-finance-reports-overview",
    );
    const attention = overview?.querySelector("[data-month-attention]");
    if (!attention) return;

    if (!total) {
      attention.innerHTML = "";
      attention.style.display = "none";
      return;
    }

    const reasons = rows
      .map((r) => {
        const description =
          r.description || r.vendor_key || r.id_light || `Expense ${r.id}`;
        const amount = r.amount ? ` — $${r.amount}` : "";
        const reason =
          r.reason ||
          "Categorization incomplete — no reporting category was assigned.";
        const tab = r.document_report;
        const tabAttr = tab?.key
          ? ` class="rol-attention-tab-link" data-report-key="${TextUtils.esc(tab.key)}"`
          : "";
        const tabNote = tab?.label
          ? ` <span${tabAttr}>[${TextUtils.esc(tab.label)}]</span>`
          : "";
        return `<li><strong>${TextUtils.esc(r.expense_date || "Date unavailable")} — ${TextUtils.esc(description)}${TextUtils.esc(amount)}</strong>${tabNote}: ${TextUtils.esc(reason)}</li>`;
      })
      .join("");
    const notShown = Math.max(0, Number(total) - rows.length);
    const remainder = notShown
      ? `<li>${notShown} additional expense${notShown === 1 ? "" : "s"} not shown.</li>`
      : "";
    const subject = `${total} expense${total === 1 ? "" : "s"}`;
    const verb = total === 1 ? "needs" : "need";
    attention.innerHTML =
      `<table class="rol-overview-table"><tbody>` +
      `<tr class="rol-status-review"><td><strong>Why this month needs attention</strong></td>` +
      `<td><strong>${subject} ${verb} a category.</strong>` +
      `<ul>${reasons}${remainder}</ul></td></tr></tbody></table>`;
    attention.querySelectorAll("[data-report-key]").forEach((el) => {
      el.addEventListener("click", () =>
        this.selectReport(el.dataset.reportKey),
      );
    });
    attention.style.display = "";
  }

  /**
   * Create the New Records panel once, as a sibling ABOVE the views container
   * (so openMonth's `viewsContainer.innerHTML = ""` never wipes it). One
   * delegated click/Enter handler opens the Set Category dialog for a card.
   */
  _ensureRecentPanel() {
    if (this._recentPanel) return this._recentPanel;
    const panel = this._doc.createElement("section");
    panel.id = "rol-finance-recent-scans";
    panel.className = "rol-recent-scans";
    const onActivate = (e) => {
      const card = e.target.closest?.("tr[data-expense-id]");
      if (!card) return;
      if (e.type === "keydown" && e.key !== "Enter" && e.key !== " ") return;
      this._openPicker(card);
    };
    panel.addEventListener("click", onActivate);
    panel.addEventListener("keydown", onActivate);
    // Insert as a sibling ABOVE viewsContainer so openMonth's innerHTML="" never
    // wipes it. safeActivateView() in dashboard-boot.js toggles panel.hidden
    // to keep it visible only on ROL Finance views.
    const parent = this._viewsContainer.parentElement;
    if (parent?.insertBefore) parent.insertBefore(panel, this._viewsContainer);
    else this._viewsContainer.appendChild(panel);
    this._recentPanel = panel;
    return panel;
  }

  /** Fetch the reporting-category list (name + colors) once and cache it. */
  async _loadCategories() {
    if (this._categories) return this._categories;
    const data = await this._http.getJSON(this._categoriesEndpoint);
    this._categories = data?.categories || [];
    return this._categories;
  }

  /**
   * Build the New Records "Set Category" dialog once. It mirrors the Verified
   * Transactions row dialog (target line → category grid → footer buttons) and
   * reuses the same `/api/recategorize-expense` endpoint, but adds a "reason it
   * needs attention" block between the target line and the category grid, and
   * lives natively in the dashboard (no report iframe / full page).
   */
  _ensurePickerDialog() {
    if (this._pickerDialog) return this._pickerDialog;
    const mk = (tag, cls, text) => {
      const e = this._doc.createElement(tag);
      if (cls) e.className = cls;
      if (text != null) e.textContent = text;
      return e;
    };
    const modal = mk("div", "cp-modal");
    modal.id = "rol-newrec-picker";
    const panel = mk("div", "cp-panel");
    const head = mk("div", "cp-head");
    const target = mk("p", "cp-target");
    head.appendChild(mk("h3", null, "Set Category"));
    head.appendChild(target);
    const reason = mk("div", "cp-reason");
    const list = mk("div", "cp-list");
    const foot = mk("div", "cp-foot");
    const msg = mk("span", "cp-msg");
    const actions = mk("div", "cp-actions");
    const askMazdaBtn = mk("button", "cp-ask-mazda", "Ask Mazda");
    const viewReceiptBtn = mk("button", "cp-view-receipt", "View Receipt");
    const closeBtn = mk("button", "cp-close", "Close");
    askMazdaBtn.type = "button";
    viewReceiptBtn.type = "button";
    closeBtn.type = "button";
    actions.appendChild(askMazdaBtn);
    actions.appendChild(viewReceiptBtn);
    actions.appendChild(closeBtn);
    foot.appendChild(msg);
    foot.appendChild(actions);
    panel.appendChild(head);
    panel.appendChild(reason);
    panel.appendChild(list);
    panel.appendChild(foot);
    modal.appendChild(panel);

    closeBtn.addEventListener("click", () => this._closePicker());
    modal.addEventListener("click", (e) => {
      if (e.target === modal) this._closePicker();
    });
    viewReceiptBtn.addEventListener("click", () => this._viewReceipt());
    askMazdaBtn.addEventListener("click", () => this._askMazda());

    const parent = this._viewsContainer.parentElement || this._viewsContainer;
    (parent.appendChild ? parent : this._viewsContainer).appendChild(modal);
    this._pickerDialog = {
      modal,
      target,
      reason,
      list,
      msg,
      viewReceiptBtn,
      askMazdaBtn,
    };
    return this._pickerDialog;
  }

  /** Open the Set Category dialog for one New Records card. */
  async _openPicker(card) {
    const d = card.dataset;
    this._activeCard = card;
    const pk = this._ensurePickerDialog();
    pk.msg.textContent = "";
    pk.msg.style.color = "";
    pk.target.innerHTML = buildCategoryPickerHeadingHtml(
      {
        description: d.description || "",
        signedAmount: d.signedAmount || "",
        date: d.date || "",
        reportingCategory: d.reportingCategory || "",
        mapLink: d.mapLink || "",
      },
      TextUtils.esc,
    );
    // The reason this record failed to auto-process — shown so mom can fix it
    // here or tell Mazda what to do.
    pk.reason.textContent = d.reason
      ? `Why it needs attention: ${d.reason}`
      : "";
    pk.reason.style.display = d.reason ? "" : "none";
    pk.viewReceiptBtn.style.display = d.receiptPresent === "1" ? "" : "none";
    pk.modal.classList.add("open");

    let cats;
    try {
      cats = await this._loadCategories();
    } catch {
      pk.msg.style.color = "#b91c1c";
      pk.msg.textContent = "Could not load categories.";
      return;
    }
    pk.list.innerHTML = "";
    for (const c of cats) {
      const sq = this._doc.createElement("div");
      sq.className = `cp-square${c.name === (d.reportingCategory || "Uncategorized") ? " current" : ""}`;
      sq.style.background = c.bg;
      sq.style.color = c.fg;
      sq.textContent = c.name;
      sq.addEventListener("click", () => this._pickCategory(c.name));
      pk.list.appendChild(sq);
    }
  }

  _closePicker() {
    if (this._pickerDialog) this._pickerDialog.modal.classList.remove("open");
    this._activeCard = null;
  }

  /** Write the chosen category, then close + refresh so the card backfills. */
  async _pickCategory(categoryName) {
    const card = this._activeCard;
    const pk = this._pickerDialog;
    if (!card || !pk) return;
    const d = card.dataset;
    pk.msg.style.color = "#6b7280";
    pk.msg.textContent = "Saving…";
    let res;
    try {
      res = await this._http.postJSON(this._recategorizeEndpoint, {
        expense_id: d.expenseId || "",
        vendor_key: d.vendorKey || "",
        description: d.description || "",
        signed_amount: d.signedAmount || "",
        date: d.date || "",
        reporting_category: categoryName,
        // No report_path → the server searches every report.html for the matching
        // row itself (report vendor_keys often diverge from the DB's) and recolors
        // it there too when found; DB-only when the record has no static row at all.
      });
    } catch (err) {
      pk.msg.style.color = "#b91c1c";
      pk.msg.textContent = `Save failed: ${err.message}`;
      return;
    }
    if (!res || res.ok === false) {
      pk.msg.style.color = "#b91c1c";
      pk.msg.textContent = res?.error || "Save failed.";
      return;
    }
    this._closePicker();
    await this.refreshStatus();
  }

  /** Reuse /api/receipt-lookup to open the stored receipt (if any). */
  async _viewReceipt() {
    const card = this._activeCard;
    const pk = this._pickerDialog;
    if (!card || !pk) return;
    const d = card.dataset;
    pk.msg.style.color = "#6b7280";
    pk.msg.textContent = "Finding receipt…";
    let res;
    try {
      res = await this._http.postJSON(this._receiptLookupEndpoint, {
        expense_id: d.expenseId || "",
        vendor_key: d.vendorKey || "",
        description: d.description || "",
        signed_amount: d.signedAmount || "",
        date: d.date || "",
      });
    } catch (err) {
      pk.msg.style.color = "#b91c1c";
      pk.msg.textContent = `Receipt lookup failed: ${err.message}`;
      return;
    }
    if (res?.ok && res.receipt_url) {
      pk.msg.textContent = "";
      globalThis.open?.(res.receipt_url, "_blank", "noopener,noreferrer");
    } else {
      pk.msg.style.color = "#b91c1c";
      pk.msg.textContent = res?.error || "No receipt on file.";
    }
  }

  /**
   * "Ask Mazda" — reuse the dashboard's InputOptionsRenderer (the same module
   * the Agents tab uses) to hand Mazda this record + its failure reason so mom
   * can tell her how to fix it. Best-effort: degrades to a message on failure.
   */
  async _askMazda() {
    const card = this._activeCard;
    const pk = this._pickerDialog;
    if (!card || !pk) return;
    const d = card.dataset;
    pk.msg.style.color = "#6b7280";
    pk.msg.textContent = "Opening Mazda…";
    try {
      const box = this._ensureMazdaBox();
      this._buildHeadlessMazdaUI(box, d);
      pk.msg.textContent = "";
      this._mazdaDialog.classList.add("open");
    } catch (err) {
      pk.msg.style.color = "#b91c1c";
      pk.msg.textContent = `Could not open Mazda: ${err.message}`;
    }
  }

  /** Build a clean, headless "Ask Mazda" UI using /api/headless-prompt. */
  _buildHeadlessMazdaUI(box, cardData) {
    box.innerHTML = "";
    const mk = (tag, cls, text) => {
      const e = this._doc.createElement(tag);
      if (cls) e.className = cls;
      if (text != null) e.textContent = text;
      return e;
    };

    // Pre-filled prompt with the card context
    const defaultPrompt =
      `# Goal\nFix this New Record so it categorizes\n\n# Record\n${cardData.description || ""} • ${cardData.signedAmount || ""} • ${cardData.date || ""}\n\n` +
      `# Expense id\n${cardData.expenseId || ""}\n\n# Why it failed\n${cardData.reason || "(uncategorized)"}\n\n# What to do\n`;

    // Layout: heading, textarea, send button, response area
    const container = mk("div");
    container.style.cssText = "display:flex;flex-direction:column;gap:10px;";

    const heading = mk("p");
    heading.innerHTML = "<strong>Ask Mazda about this record:</strong>";
    heading.style.cssText = "margin:0;font-size:0.9rem;color:#666;";

    const textarea = mk("textarea");
    textarea.value = defaultPrompt;
    textarea.style.cssText =
      "min-height:120px;padding:8px;border:1px solid #bbb;border-radius:4px;font-family:monospace;font-size:0.85rem;resize:vertical;";

    const buttonRow = mk("div");
    buttonRow.style.cssText = "display:flex;gap:8px;";

    const sendBtn = mk("button", null, "Send to Mazda");
    sendBtn.type = "button";
    sendBtn.style.cssText =
      "flex:1;padding:8px 12px;background:#4c6ef5;color:#fff;border:0;border-radius:4px;cursor:pointer;font-weight:600;";

    const clearBtn = mk("button", null, "Clear");
    clearBtn.type = "button";
    clearBtn.style.cssText =
      "flex:1;padding:8px 12px;background:#6c757d;color:#fff;border:0;border-radius:4px;cursor:pointer;";

    buttonRow.appendChild(sendBtn);
    buttonRow.appendChild(clearBtn);

    const status = mk("div");
    status.style.cssText = "min-height:1.4em;font-size:0.85rem;color:#555;";

    const responseArea = mk("div");
    responseArea.style.cssText =
      "border-top:1px solid #ddd;padding-top:10px;max-height:300px;overflow-y:auto;font-size:0.85rem;line-height:1.5;";

    clearBtn.addEventListener("click", () => {
      textarea.value = defaultPrompt;
      responseArea.innerHTML = "";
      status.textContent = "";
      textarea.focus();
    });

    sendBtn.addEventListener("click", async () => {
      const prompt = textarea.value.trim();
      if (!prompt) {
        status.style.color = "#b91c1c";
        status.textContent = "Nothing to send.";
        return;
      }
      sendBtn.disabled = true;
      status.style.color = "#6b7280";
      status.textContent = "Sending to Mazda…";
      responseArea.innerHTML = "";

      try {
        const res = await this._http.postJSON("/api/headless-prompt", {
          agent: this._mazdaAgentId,
          prompt,
        });
        sendBtn.disabled = false;

        if (res?.ok) {
          status.style.color = "#059669";
          status.textContent = "✓ Mazda replied:";
          responseArea.innerHTML = `<div style="white-space:pre-wrap;background:#f5f5f5;padding:8px;border-radius:4px;border-left:3px solid #059669;">${this._escapeHtml(res.output || "(no response)")}</div>`;
        } else {
          status.style.color = "#b91c1c";
          status.textContent = `Error: ${res?.error || "Unknown error"}`;
          responseArea.innerHTML = "";
        }
      } catch (err) {
        sendBtn.disabled = false;
        status.style.color = "#b91c1c";
        status.textContent = `Request failed: ${err.message}`;
        responseArea.innerHTML = "";
      }
    });

    container.appendChild(heading);
    container.appendChild(textarea);
    container.appendChild(buttonRow);
    container.appendChild(status);
    container.appendChild(responseArea);
    box.appendChild(container);

    textarea.focus();
  }

  _escapeHtml(text) {
    const div = this._doc.createElement("div");
    div.textContent = text;
    return div.innerHTML;
  }

  /** Lazily build the Ask Mazda sub-dialog that hosts the InputOptions box. */
  _ensureMazdaBox() {
    if (this._mazdaBox) return this._mazdaBox;
    const mk = (tag, cls, text) => {
      const e = this._doc.createElement(tag);
      if (cls) e.className = cls;
      if (text != null) e.textContent = text;
      return e;
    };
    const modal = mk("div", "mz-modal");
    modal.id = "rol-newrec-mazda";
    const panel = mk("div", "mz-panel");
    const head = mk("div", "mz-head");
    head.appendChild(mk("h3", null, "Ask Mazda"));
    const body = mk("div", "mz-body");
    const box = mk("div", null);
    box.id = "rol-newrec-mazda-box";
    body.appendChild(box);
    const foot = mk("div", "mz-foot");
    const back = mk("button", "mz-back", "Back");
    back.type = "button";
    back.addEventListener("click", () => modal.classList.remove("open"));
    foot.appendChild(back);
    panel.appendChild(head);
    panel.appendChild(body);
    panel.appendChild(foot);
    modal.appendChild(panel);
    modal.addEventListener("click", (e) => {
      if (e.target === modal) modal.classList.remove("open");
    });
    const parent = this._viewsContainer.parentElement || this._viewsContainer;
    (parent.appendChild ? parent : this._viewsContainer).appendChild(modal);
    this._mazdaDialog = modal;
    this._mazdaBox = box;
    return box;
  }

  /** Inject one month tab per configured month (once). */
  buildMonthTabs() {
    for (const m of this._months) {
      const tab = this._doc.createElement("button");
      tab.type = "button";
      tab.className = "tab month-tab";
      tab.dataset.monthKey = m.key;
      tab.textContent = m.label;
      this._nav.appendChild(tab);
    }
  }

  /**
   * Open a month's document level: hide the month tabs behind the injected
   * Back tab, fetch this month's report list (cached per month key), and
   * (re)build its document tabs/views.
   */
  async openMonth(monthKey) {
    const month = this._months.find((m) => m.key === monthKey);
    if (!month) return;
    this._activeMonthKey = monthKey;

    this._nav.querySelectorAll(".tab[data-month-key]").forEach((t) => {
      t.classList.toggle("active", t.dataset.monthKey === monthKey);
    });
    this._nav.querySelectorAll(VIEW_TABS).forEach((t) => {
      t.classList.remove("active");
    });
    this._enterMonthDetail();

    let reports = this._reportsByMonth.get(monthKey);
    if (!reports) {
      try {
        reports = await this._http.getJSON(
          `${this._endpoint}?month=${encodeURIComponent(monthKey)}`,
        );
        this._reportsByMonth.set(monthKey, reports);
      } catch (e) {
        this._nav.querySelectorAll(".tab[data-report-key]").forEach((t) => {
          t.remove();
        });
        this._viewsContainer.innerHTML = `<section id="rol-finance-reports-error" class="view active"><p class="am-warn">Failed to load reports: ${TextUtils.esc(e.message)}</p></section>`;
        return;
      }
    }
    this.reports = reports;

    this._nav.querySelectorAll(".tab[data-report-key]").forEach((t) => {
      t.remove();
    });
    this._viewsContainer.innerHTML = "";
    this.buildOverview(reports, month);
    this.buildTabsAndViews(reports);
    this.openOverview();
  }

  /**
   * Whether a report's status means a human still needs to look at it
   * (review/fail) rather than a finished pass. Single source of truth for
   * the "needs attention" condition, shared by renderAttentionReasonHtml
   * (which section to show above the iframe) and buildTabsAndViews (whether
   * to collapse the iframe to Verified Transactions only) — see the design
   * note on showOnlyVerifiedTransactions.
   * @param {RolFinanceReport["status"]} status
   * @returns {boolean}
   */
  static needsAttention(status) {
    return status === "fail" || status === "review";
  }

  /**
   * Map a report's status to a CSS class + human label for the overview row.
   * @param {RolFinanceReport["status"]} status
   * @returns {{cls: string, label: string}|null}
   */
  static statusInfo(status) {
    switch (status) {
      case "pass":
        return { cls: "rol-status-pass", label: "Finished" };
      case "review":
        return { cls: "rol-status-review", label: "In progress" };
      case "missing":
        return { cls: "rol-status-fail", label: "Not started" };
      case "fail":
        return { cls: "rol-status-fail", label: "Failed" };
      default:
        return null;
    }
  }

  /** Build the month landing view, including completed receipt-only progress. */
  buildOverview(reports, month) {
    const view = this._doc.createElement("section");
    view.id = "rol-finance-reports-overview";
    view.className = "view";

    const heading = this._doc.createElement("h2");
    heading.textContent = `${month.label} — Document Status`;
    view.appendChild(heading);

    const attention = this._doc.createElement("div");
    attention.dataset.monthAttention = "1";
    attention.style.display = "none";
    view.appendChild(attention);

    const rows = reports
      .map((r) => ({
        r,
        info:
          r.key === "receipt-only"
            ? {
                cls: r.receipt_count ? "rol-status-pass" : "rol-status-review",
                label: r.receipt_count
                  ? `${r.receipt_count} receipt${r.receipt_count === 1 ? "" : "s"} processed`
                  : "No receipts processed",
              }
            : RolFinanceReportsController.statusInfo(r.status),
      }))
      .filter(({ info }) => info)
      .map(
        ({ r, info }) =>
          `<tr class="${info.cls}" data-report-key="${TextUtils.esc(r.key)}"><td>${TextUtils.esc(r.label)}</td><td>${TextUtils.esc(info.label)}</td></tr>`,
      )
      .join("");

    view.insertAdjacentHTML(
      "beforeend",
      `<table class="rol-overview-table">
        <thead><tr><th>Document</th><th>Status</th></tr></thead>
        <tbody>${rows}</tbody>
      </table>`,
    );

    view.querySelectorAll("tr[data-report-key]").forEach((row) => {
      row.addEventListener("click", () =>
        this.selectReport(row.dataset.reportKey),
      );
    });

    this._viewsContainer.appendChild(view);
  }

  openOverview() {
    this._activateView("rol-finance-reports-overview");
  }

  /**
   * Pure view method: render the "New Records" markup from a
   * GET /api/rol-finance-recent-reports payload ({ latest, items }).
   * The latest-processed report is always shown (prepended ahead of
   * `items` if not already present), then the rest of `items` fills the
   * remaining slots — `items` is already sorted needs-attention-first by
   * the server, so a verified (now-passing) report naturally drops toward
   * the end and the next queued report takes its place. Capped at 5 rows
   * total so "up to 5 rows show at all times" holds regardless of how many
   * candidates exist. Rows are styled/behave like Verified Transactions
   * rows (whole row clickable, color-coded by status) rather than as
   * plain text links, so a human can scan/verify faster.
   */
  renderRecentReportsHtml({ latest, items = [] } = {}) {
    const dedupeKey = (r) => `${r.key}__${r.month_key}`;
    const seen = new Set();
    const combined = [];
    for (const r of latest ? [latest, ...items] : items) {
      const k = dedupeKey(r);
      if (seen.has(k)) continue;
      seen.add(k);
      combined.push(r);
    }

    const rows = combined
      .slice(0, 5)
      .map((r) => {
        const info = RolFinanceReportsController.statusInfo(r.status) || {
          cls: "",
          label: "",
        };
        const monthLabel =
          this._months.find((m) => m.key === r.month_key)?.label || r.month_key;
        const attentionCls = r.needs_attention
          ? " rol-recent-needs-attention"
          : "";
        return `<tr class="${info.cls}${attentionCls}" data-recent-url="${TextUtils.esc(r.url)}" title="Click to open report.html"><td>${TextUtils.esc(r.label)} — ${TextUtils.esc(monthLabel)}</td><td>${TextUtils.esc(info.label)}</td></tr>`;
      })
      .join("");

    if (!rows) {
      return `<h3>New Records</h3><p class="rol-recent-empty">No records processed yet.</p>`;
    }
    return `
      <h3>New Records</h3>
      <table class="rol-overview-table rol-recent-table">
        <tbody>${rows}</tbody>
      </table>`;
  }

  /**
   * Inject one tab + one view per report.
   * Existing reports get a reprocess bar above the iframe.
   * Missing reports get a red tab + placeholder.
   * @param {RolFinanceReport[]} reports
   */
  buildTabsAndViews(reports) {
    for (const r of reports) {
      const missing = !r.exists;
      const receiptCount =
        r.key === "receipt-only" && Number.isInteger(r.receipt_count)
          ? r.receipt_count
          : null;
      const tab = this._doc.createElement("button");
      tab.type = "button";
      const statusClass =
        r.status === "fail"
          ? " report-missing"
          : r.status === "review"
            ? " status-yellow"
            : r.status === "pass"
              ? " status-green"
              : "";
      tab.className = `tab${missing ? " report-missing" : statusClass}${receiptCount > 0 ? " receipt-progress" : ""}`;
      tab.dataset.reportKey = r.key;
      tab.textContent =
        receiptCount == null ? r.label : `${r.label} (${receiptCount})`;
      this._nav.appendChild(tab);

      const view = this._doc.createElement("section");
      view.id = `rol-finance-report-${r.key}`;
      view.className = "view";
      if (r.exists) {
        const bar = this.buildReprocessBar(r);
        view.appendChild(bar);
        // Red and yellow reports: explain why the document needs attention
        // and what to do next above the Verified Transactions iframe, which
        // hides the report's own Overall Result / verification sections.
        const attentionHtml = this.renderAttentionReasonHtml(r);
        if (attentionHtml) view.insertAdjacentHTML("beforeend", attentionHtml);
        const iframe = this._doc.createElement("iframe");
        iframe.className = "plan-frame";
        iframe.src = r.url;
        // A review/fail report is left uncollapsed: the attention box above
        // (renderAttentionReasonHtml) only carries free-text badge/summary/
        // issues the server could regex out of the page, which misses
        // context that lives solely in prose (e.g. an Overall Result
        // paragraph with no status-fail/status-warn span). The full report —
        // Overall Result, Verification Summary, Account Reconciliation, etc.
        // — is what actually explains a yellow/red tab, so it must stay
        // visible instead of being hidden behind Verified Transactions only.
        if (!RolFinanceReportsController.needsAttention(r.status)) {
          iframe.addEventListener("load", () =>
            this.showOnlyVerifiedTransactions(iframe),
          );
        }
        view.appendChild(iframe);
      } else {
        view.innerHTML = "<p>Missing report.html for this report.</p>";
      }
      this._viewsContainer.appendChild(view);
    }
  }

  /**
   * Render the reason and next action for a red or yellow report.
   * @param {RolFinanceReport} r
   * @returns {string}
   */
  renderAttentionReasonHtml(r) {
    if (!r || !RolFinanceReportsController.needsAttention(r.status)) return "";
    const d = r.attention_detail || r.failure_detail;
    if (!d) return "";
    const isReview = r.status === "review";
    const issues = (d.issues || [])
      .map(
        (i) =>
          `<li><strong>${TextUtils.esc(i.section)}</strong> — ${TextUtils.esc(i.status)}: ${TextUtils.esc(i.text)}</li>`,
      )
      .join("");
    const recommendedAction =
      d.recommended_action ||
      (isReview
        ? "Review the unresolved items below and decide or correct each one."
        : "Resolve the items below, then reprocess the document.");
    return `<div class="doc-failure-reason${isReview ? " doc-review-reason" : ""}">
      <h3>${isReview ? "Document Review Reason" : "Document Failure Reason"}</h3>
      ${d.badge ? `<p class="dfr-badge">${TextUtils.esc(d.badge)}</p>` : ""}
      ${d.summary ? `<p class="dfr-summary">${TextUtils.esc(d.summary)}</p>` : ""}
      ${
        issues
          ? `<p class="dfr-todo">${isReview ? "Items needing review:" : "To clear the red state, resolve:"}</p><ul>${issues}</ul>`
          : ""
      }
      <p class="dfr-action"><strong>Recommended action:</strong> ${TextUtils.esc(recommendedAction)}</p>
    </div>`;
  }

  /** Backward-compatible method used by existing callers/tests. */
  renderFailureReasonHtml(r) {
    return this.renderAttentionReasonHtml(r);
  }

  /**
   * Build the reprocess action bar for one report. Returns a <div> containing
   * a "Reprocess Document" button and an inline status span. The button click
   * delegates to reprocessDocument (Command pattern over HttpClient).
   */
  buildReprocessBar(r) {
    const bar = this._doc.createElement("div");
    bar.className = "reprocess-bar";

    const btn = this._doc.createElement("button");
    btn.type = "button";
    btn.className = "reprocess-btn";
    btn.textContent = "Reprocess Document";

    const status = this._doc.createElement("span");
    status.className = "reprocess-status";

    bar.appendChild(btn);
    bar.appendChild(status);

    btn.addEventListener("click", () =>
      this.reprocessDocument(r.key, r.url, btn, status),
    );

    return bar;
  }

  /**
   * Re-run the full intake pipeline (facade + Mazda) for this report's source
   * document. Programs to HttpClient (postJSON) and renders the inline result
   * via renderReprocessResult (a pure view method).
   */
  async reprocessDocument(_key, url, buttonEl, statusEl) {
    if (buttonEl) buttonEl.disabled = true;
    if (statusEl) statusEl.textContent = "Reprocessing…";
    try {
      const result = await this._http.postJSON(this._reprocessEndpoint, {
        report_url: url,
      });
      this.renderReprocessResult(statusEl, result);
    } catch (e) {
      if (statusEl) statusEl.textContent = `Error: ${TextUtils.esc(e.message)}`;
    } finally {
      if (buttonEl) buttonEl.disabled = false;
    }
  }

  /**
   * Pure view update: render a pipeline result into the status span.
   * Reuses describePipelineStage from DocumentPipelineController so the
   * stage-formatting logic is not duplicated.
   */
  renderReprocessResult(statusEl, result) {
    if (!statusEl) return;
    if (!result.ok && result.error) {
      statusEl.textContent = `Failed: ${result.error}`;
      return;
    }
    const stages = (result.stages || []).map(describePipelineStage);
    const parts = stages.map((s) =>
      s.summary
        ? `${s.name}: ${s.status} (${s.summary})`
        : `${s.name}: ${s.status}`,
    );
    statusEl.textContent =
      parts.join(" · ") || (result.ok ? "Dispatched to Mazda" : "Error");
  }

  /**
   * Reach into a same-origin report iframe and hide every <section> except
   * the one containing #verified-transactions.
   */
  showOnlyVerifiedTransactions(iframe) {
    let doc;
    try {
      doc = iframe.contentDocument;
    } catch {
      return;
    }
    if (!doc) return;
    const vt = doc.getElementById("verified-transactions");
    if (!vt) return;
    const keep = vt.closest("section");
    if (!keep || !keep.parentElement) return;
    for (const child of keep.parentElement.children) {
      if (child !== keep && child.tagName === "SECTION") {
        child.style.display = "none";
      }
    }
  }

  /** Highlight a document tab (within the current month) and open its view. */
  selectReport(key) {
    const tab = this._nav.querySelector(`[data-report-key="${key}"]`);
    if (tab) {
      this._nav.querySelectorAll(".tab[data-report-key]").forEach((t) => {
        t.classList.toggle("active", t === tab);
      });
      this._nav.querySelectorAll(VIEW_TABS).forEach((t) => {
        t.classList.remove("active");
      });
    }
    this.openReport(key);
  }

  openReport(key) {
    this._activateView(`rol-finance-report-${key}`);
  }

  // ── Expense-stored polling ─────────────────────────────────────────────────

  /**
   * Start polling /api/expense-stored-events every 15 s. No-op if setInterval
   * was not injected (polling is disabled by default in tests).
   * Idempotent: calling more than once does not start additional timers.
   */
  startPolling() {
    if (!this._setInterval || this._pollTimer != null) return;
    this._pollTimer = this._setInterval(
      () => this._pollStoredExpenses(),
      15_000,
    );
  }

  /** Stop the expense-stored poll (e.g. on teardown). */
  stopPolling() {
    if (this._pollTimer == null) return;
    this._clearInterval(this._pollTimer);
    this._pollTimer = null;
  }

  async _pollStoredExpenses() {
    let shouldReload = false;
    try {
      const events = await this._http.getJSON(
        `${this._expenseEventsEndpoint}?since=${this._lastEventTs}`,
      );
      if (Array.isArray(events) && events.length > 0) {
        this._lastEventTs = Math.max(...events.map((e) => e.stored_at));
        shouldReload = true;
      }
    } catch {
      // Network error — silently ignore; retry on the next tick.
    }
    try {
      const state = await this._http.getJSON(this._intakeStateEndpoint);
      const token = state?.token;
      if (typeof token === "string") {
        if (this._lastIntakeToken !== null && token !== this._lastIntakeToken) {
          shouldReload = true;
        }
        this._lastIntakeToken = token;
      }
    } catch {
      // Fail soft: expense events and status panels continue polling.
    }
    if (shouldReload) this._reloadOpenIframes();
    // Refresh every tick (not just when an expense-stored event fires): a
    // report can flip from review/fail to pass via the verification workflow
    // alone, with no expense-stored event, and New Records must still drop
    // it + pull the next queued document up within one poll interval.
    this.refreshStatus();
  }

  /**
   * Reload any open (accessible) report iframes so the receipt-present markers
   * re-run after Mazda stores a new expense + receipt.
   */
  _reloadOpenIframes() {
    this._viewsContainer
      .querySelectorAll("iframe.plan-frame")
      .forEach((iframe) => {
        let accessible = false;
        try {
          accessible = iframe.contentDocument != null;
        } catch {
          /* cross-origin — skip */
        }
        if (accessible) {
          // biome-ignore lint/correctness/noSelfAssign: triggers iframe reload
          iframe.src = iframe.src;
        }
      });
  }
}
