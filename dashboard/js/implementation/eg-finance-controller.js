/**
 * EgFinanceController — the EG Finances tab: EG Adams' own books (org 3,
 * eg_adams_finance), by year and month, read-only.
 *
 * The sub-nav holds Back, one tab per year that has records, and the selected
 * year's month tabs (the same teal `.month-tab`s ROL Finance → Reports uses).
 * A year tab shows that year's months with counts and totals; a month tab
 * shows the month's expenses and bank transactions.
 *
 * Every figure comes from finance/eg_books.py through two GET routes; nothing
 * here writes. All text goes into the page as textContent, never as HTML.
 *
 * Programs to interfaces: http (getJSON), doc (createElement), and the view
 * callbacks are injected by js/boot/eg-finance.js.
 */
export class EgFinanceController {
  constructor({
    http,
    nav,
    view,
    doc = globalThis.document,
    activateView = () => {},
    viewId = "eg-finance",
    monthsEndpoint = "/api/eg-finance/months",
    monthEndpoint = "/api/eg-finance/month",
  }) {
    this._http = http;
    this._nav = nav;
    this._view = view;
    this._doc = doc;
    this._activateView = activateView;
    this._viewId = viewId;
    this._monthsEndpoint = monthsEndpoint;
    this._monthEndpoint = monthEndpoint;
    this._years = [];
    this._year = null;
    this._monthKey = null;
  }

  /** Load the years afresh and show the latest one. */
  async open() {
    this._activateView(this._viewId);
    this._message("Loading EG's books…");
    let data;
    try {
      data = await this._http.getJSON(this._monthsEndpoint);
    } catch (err) {
      this._message(`Could not read EG's books: ${err?.message || err}`, true);
      return;
    }
    if (data?.error) {
      this._message(`Could not read EG's books: ${data.error}`, true);
      return;
    }
    this._years = Array.isArray(data?.years) ? data.years : [];
    this._database = data?.database || "";
    this._renderYearTabs();
    if (!this._years.length) {
      this._message("EG's books hold no records yet.");
      return;
    }
    const keep = this._years.find((y) => y.year === this._year);
    this.selectYear((keep || this._years[this._years.length - 1]).year);
  }

  selectYear(year) {
    const entry = this._years.find((y) => y.year === year);
    if (!entry) return;
    this._year = year;
    this._monthKey = null;
    this._markActive(
      ".tab.eg-year-tab",
      (t) => t.dataset.year === String(year),
    );
    this._renderMonthTabs(entry);
    this._activateView(this._viewId);
    this._renderYear(entry);
  }

  async openMonth(monthKey) {
    this._monthKey = monthKey;
    this._markActive(".tab.month-tab", (t) => t.dataset.monthKey === monthKey);
    this._activateView(this._viewId);
    this._message("Loading…");
    let data;
    try {
      data = await this._http.getJSON(
        `${this._monthEndpoint}?month=${encodeURIComponent(monthKey)}`,
      );
    } catch (err) {
      this._message(`Could not read ${monthKey}: ${err?.message || err}`, true);
      return;
    }
    if (this._monthKey !== monthKey) return; // another month was chosen meanwhile
    if (data?.error) {
      this._message(`Could not read ${monthKey}: ${data.error}`, true);
      return;
    }
    this._renderMonth(data);
  }

  // ── nav ──────────────────────────────────────────────────────────────────

  _clearTabs(selector) {
    this._nav.querySelectorAll(selector).forEach((t) => {
      t.remove();
    });
  }

  _tab(label, className, onClick) {
    const tab = this._doc.createElement("button");
    tab.type = "button";
    tab.className = className;
    tab.textContent = label;
    tab.addEventListener("click", onClick);
    this._nav.appendChild(tab);
    return tab;
  }

  _renderYearTabs() {
    this._clearTabs(".tab.eg-year-tab");
    this._clearTabs(".tab.month-tab");
    for (const y of this._years) {
      const tab = this._tab(String(y.year), "tab eg-year-tab", () =>
        this.selectYear(y.year),
      );
      tab.dataset.year = String(y.year);
    }
  }

  _renderMonthTabs(entry) {
    this._clearTabs(".tab.month-tab");
    for (const m of entry.months) {
      const tab = this._tab(m.label, "tab month-tab", () =>
        this.openMonth(m.key),
      );
      tab.dataset.monthKey = m.key;
    }
  }

  _markActive(selector, isActive) {
    this._nav.querySelectorAll(selector).forEach((t) => {
      t.classList.toggle("active", isActive(t));
    });
  }

  // ── view ─────────────────────────────────────────────────────────────────

  _el(tag, text, className) {
    const e = this._doc.createElement(tag);
    if (text !== undefined && text !== null) e.textContent = String(text);
    if (className) e.className = className;
    return e;
  }

  _message(text, isError = false) {
    this._view.innerHTML = "";
    this._view.appendChild(
      this._el("p", text, isError ? "eg-finance-error" : "eg-finance-note"),
    );
  }

  _heading(title) {
    this._view.innerHTML = "";
    this._view.appendChild(this._el("h2", title));
    this._view.appendChild(
      this._el(
        "p",
        `EG Adams' own books (org 3${this._database ? `, ${this._database}` : ""}). Read-only.`,
        "eg-finance-note",
      ),
    );
  }

  _table(caption, headers, rows, numericColumns = []) {
    const table = this._el("table", null, "eg-finance-table");
    if (caption) table.appendChild(this._el("caption", caption));
    const head = this._el("tr");
    headers.forEach((h, i) => {
      head.appendChild(
        this._el("th", h, numericColumns.includes(i) ? "number" : ""),
      );
    });
    const thead = this._el("thead");
    thead.appendChild(head);
    table.appendChild(thead);
    const body = this._el("tbody");
    for (const cells of rows) {
      const tr = this._el("tr");
      cells.forEach((c, i) => {
        tr.appendChild(
          this._el("td", c, numericColumns.includes(i) ? "number" : ""),
        );
      });
      body.appendChild(tr);
    }
    table.appendChild(body);
    return table;
  }

  _renderYear(entry) {
    this._heading(`EG Finances — ${entry.year}`);
    const rows = entry.months.map((m) => [
      m.label,
      m.expense_count,
      m.expense_total,
      m.transaction_count,
      m.debit_total,
      m.credit_total,
    ]);
    rows.push([
      `All of ${entry.year}`,
      entry.expense_count,
      entry.expense_total,
      entry.transaction_count,
      "",
      "",
    ]);
    const table = this._table(
      "Pick a month above to see its records.",
      ["Month", "Expenses", "Expense total", "Bank rows", "Debits", "Credits"],
      rows,
      [1, 2, 3, 4, 5],
    );
    this._view.appendChild(table);
  }

  _renderMonth(data) {
    this._heading(`EG Finances — ${data.label}`);
    const expenses = Array.isArray(data.expenses) ? data.expenses : [];
    const transactions = Array.isArray(data.transactions)
      ? data.transactions
      : [];
    this._view.appendChild(
      this._table(
        `Expenses: ${expenses.length}, total ${data.expense_total}`,
        ["Date", "Description", "Category", "Method", "Verified", "Amount"],
        expenses.map((e) => [
          e.date,
          e.description,
          e.category || "Uncategorized",
          e.method,
          e.human_verified ? "yes" : "",
          e.amount,
        ]),
        [5],
      ),
    );
    this._view.appendChild(
      this._table(
        `Bank transactions: ${transactions.length}, debits ${data.debit_total}, credits ${data.credit_total}`,
        ["Date", "Description", "Type", "Category", "Account", "Amount"],
        transactions.map((t) => [
          t.date,
          t.description,
          t.type,
          t.category,
          t.account,
          t.amount,
        ]),
        [5],
      ),
    );
  }
}
