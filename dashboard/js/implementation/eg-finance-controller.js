import { paintRow, UNCATEGORIZED } from "./eg-category-picker.js";

/**
 * EgFinanceController — the EG Finances tab: EG Adams' own books (org 3,
 * eg_adams_finance), by year and month, read-only.
 *
 * The sub-nav holds Back, one tab per year that has records, and the selected
 * year's month tabs (the same teal `.month-tab`s ROL Finance → Reports uses).
 * A year tab shows that year's months with counts and totals; a month tab
 * shows the month the way a ROL report shows a statement: a "Verified
 * Transactions" window of the month's bank rows, each painted in its
 * category's colours (grey for Uncategorized). Clicking a row opens the
 * injected Set Category dialog (eg-category-picker.js), the one thing on this
 * tab that writes -- to EG's own books only. The month's expenses sit below,
 * folded away.
 *
 * Every figure comes from finance/eg_books.py through GET routes. All text
 * goes into the page as textContent, never as HTML.
 *
 * Programs to interfaces: http (getJSON), doc (createElement), the picker and
 * the view callbacks are injected by js/boot/eg-finance.js.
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
    categoriesEndpoint = "/api/eg-finance/categories",
    picker = null,
  }) {
    this._http = http;
    this._nav = nav;
    this._view = view;
    this._doc = doc;
    this._activateView = activateView;
    this._viewId = viewId;
    this._monthsEndpoint = monthsEndpoint;
    this._monthEndpoint = monthEndpoint;
    this._categoriesEndpoint = categoriesEndpoint;
    this._picker = picker;
    this._categoriesLoaded = false;
    this._categoriesError = "";
    this._years = [];
    this._year = null;
    this._monthKey = null;
    this._bank = "Unassigned";
    this._banks = [
      "Bank of America",
      "Wells Fargo",
      "Chase",
      "American Momentum",
    ];
  }

  /** Load the years afresh and show the latest one. */
  async open() {
    this._activateView(this._viewId);
    this._clearTabs(".tab.eg-bank-tab"); // they belong to a month no longer shown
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
    this._bank = "Unassigned";
    this._clearTabs(".tab.eg-bank-tab");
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
    this._bank = "Unassigned";
    this._clearTabs(".tab.eg-bank-tab");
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
    await this._loadCategories();
    if (this._monthKey !== monthKey) return;
    this._renderMonth(data);
  }

  /** The dialog's squares, from EG's own categories table, read once. */
  async _loadCategories() {
    if (!this._picker || this._categoriesLoaded) return;
    try {
      const data = await this._http.getJSON(this._categoriesEndpoint);
      if (data?.error) throw new Error(data.error);
      this._picker.setCategories(data?.categories || []);
      this._categoriesLoaded = true;
      this._categoriesError = "";
    } catch (err) {
      this._categoriesError = err?.message || String(err);
    }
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
        `EG Adams' own books (org 3${this._database ? `, ${this._database}` : ""}).`,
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
    const transactions = (
      Array.isArray(data.transactions) ? data.transactions : []
    ).map((t) => ({ ...t })); // ours to change when a category is saved
    this._renderBankTabs(data, transactions);
    this._view.appendChild(
      this._verifiedTransactions(data, this._bankRows(transactions)),
    );
    const folded = this._el("details", null, "eg-finance-expenses");
    folded.appendChild(
      this._el(
        "summary",
        `Expenses: ${expenses.length}, total ${formatMoney(data.expense_total)}`,
      ),
    );
    const table = this._table(
      null,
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
    );
    Array.from(table.querySelector("tbody").children).forEach((tr, i) => {
      tr.dataset.expenseId = String(expenses[i]?.id ?? "");
      tr.children[2]?.classList.add("eg-expense-category");
    });
    folded.appendChild(table);
    this._view.appendChild(folded);
  }

  /** ROL Reports' document-tab level, retained for EG's four bank views. */
  _renderBankTabs(data, transactions) {
    this._clearTabs(".tab.eg-bank-tab");
    const knownBanks = this._banks.filter((bank) =>
      transactions.some((t) => (t.bank || t.bank_name) === bank),
    );
    const hasUnassigned = transactions.some((t) => {
      const bank = t.bank || t.bank_name;
      return !bank || !this._banks.includes(bank);
    });
    const tabs = [...knownBanks, ...(hasUnassigned ? ["Unassigned"] : [])];
    this._bank =
      tabs.find((bank) => this._bank === bank) ||
      tabs.find((bank) => this._bankRows(transactions, bank).length) ||
      tabs[0] ||
      "Unassigned";
    for (const bank of tabs) {
      const tab = this._tab(bank, "tab eg-bank-tab", () => {
        this._bank = bank;
        this._markActive(".tab.eg-bank-tab", (t) => t.dataset.bank === bank);
        this._view
          .querySelector(".eg-vt-card")
          ?.replaceWith(
            this._verifiedTransactions(data, this._bankRows(transactions)),
          );
      });
      tab.dataset.bank = bank;
      if (bank === this._bank) tab.classList.add("active");
    }
  }

  _bankRows(transactions, bank = this._bank) {
    return transactions.filter((t) => {
      const attributed = t.bank || t.bank_name;
      return bank === "Unassigned"
        ? !attributed || !this._banks.includes(attributed)
        : attributed === bank;
    });
  }

  /** The ROL report's "Verified Transactions" window, for EG's bank rows. */
  _verifiedTransactions(data, transactions) {
    const card = this._el("section", null, "eg-vt-card");
    card.appendChild(this._el("h2", "Verified Transactions"));
    card.appendChild(this._el("p", `Bank: ${this._bank}`, "muted"));
    if (!transactions.length) {
      card.appendChild(
        this._el(
          "p",
          `No EG transactions are recorded for ${this._bank} in ${data.label}.`,
          "muted",
        ),
      );
    }
    const uncategorized = transactions.filter(
      (t) => (t.category || "Uncategorized") === "Uncategorized",
    ).length;
    card.appendChild(
      this._el(
        "p",
        `The ${transactions.length} ${this._bank} bank transactions from EG's statements for ${data.label}` +
          ` (debits ${formatMoney(sumAmounts(transactions, (t) => t.type !== "CREDIT"))}, credits ${formatMoney(sumAmounts(transactions, (t) => t.type === "CREDIT"))}),` +
          ` ${uncategorized} of them uncategorized. Click a row to set its category; the vendor key` +
          " you save with it goes into EG's vendor key file.",
        "muted",
      ),
    );
    if (this._categoriesError) {
      card.appendChild(
        this._el(
          "p",
          `Categories could not be read, so rows cannot be set yet: ${this._categoriesError}`,
          "eg-finance-error",
        ),
      );
    }
    const table = this._el(
      "table",
      null,
      "eg-finance-table eg-vt-table verified-transactions-table",
    );
    table.id = "eg-verified-transactions";
    const head = this._el("tr");
    for (const [h, cls] of [
      ["Description", ""],
      ["Amount", "number"],
      ["Date", ""],
      ["Category", ""],
    ]) {
      head.appendChild(this._el("th", h, cls));
    }
    const thead = this._el("thead");
    thead.appendChild(head);
    table.appendChild(thead);
    const body = this._el("tbody");
    const clickable = Boolean(this._picker) && !this._categoriesError;
    for (const t of transactions) {
      const tr = this._el("tr");
      tr.dataset.transactionId = String(t.id);
      tr.dataset.vendorKey = t.suggested_vendor_key || "";
      if (clickable) tr.title = "Click row to open category picker";
      tr.appendChild(this._el("td", t.description));
      tr.appendChild(this._el("td", formatMoney(t.amount), "number"));
      tr.appendChild(this._el("td", t.date));
      tr.appendChild(
        this._el("td", t.category || "Uncategorized", "eg-vt-category"),
      );
      paintRow(tr, {
        name: t.category || "Uncategorized",
        cls: t.cls || UNCATEGORIZED.cls,
        bg: t.bg || UNCATEGORIZED.bg,
        fg: t.fg || UNCATEGORIZED.fg,
      });
      if (clickable) {
        tr.addEventListener("click", () =>
          this._picker.open(
            { ...t, amount: formatMoney(t.amount) },
            tr,
            (res) => {
              this._rowFiled(t, res);
              this._expenseFiled(res);
            },
          ),
        );
      }
      body.appendChild(tr);
    }
    table.appendChild(body);
    card.appendChild(table);
    return card;
  }

  /** After a pick, the row a bank tab is redrawn from holds what was saved. */
  _rowFiled(row, res) {
    const { category, category_id, cls, bg, fg } = res;
    Object.assign(row, { category, category_id, cls, bg, fg });
    if (res.vendor_saved) row.suggested_vendor_key = res.vendor_key;
  }

  /** After a pick, the folded Expenses table shows the expense's new category. */
  _expenseFiled(res) {
    if (res?.expense_id === null || res?.expense_id === undefined) return;
    this._view.querySelectorAll("tr").forEach((tr) => {
      if (tr.dataset.expenseId !== String(res.expense_id)) return;
      const cell = tr.querySelector(".eg-expense-category");
      if (cell) cell.textContent = res.category;
    });
  }
}

/** The exact total, in cents, of the rows `counts` picks: "-2100.00". */
function sumAmounts(transactions, counts) {
  const cents = transactions
    .filter(counts)
    .reduce((sum, t) => sum + Math.round(Number(t.amount) * 100), 0);
  return (cents / 100).toFixed(2);
}

/** "-4.11" → "-$4.11", the way a ROL report shows a signed amount. */
export function formatMoney(value) {
  const text = String(value ?? "").trim();
  if (!text) return "";
  const negative = text.startsWith("-");
  const digits = negative ? text.slice(1) : text;
  return `${negative ? "-" : ""}$${digits}`;
}
