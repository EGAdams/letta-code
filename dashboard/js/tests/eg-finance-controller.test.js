import { describe, expect, test } from "bun:test";
import { EgFinanceController } from "../implementation/eg-finance-controller.js";
import { FakeDocument } from "./_fake-dom.js";

const MONTHS = {
  database: "eg_adams_finance",
  years: [
    {
      year: 2024,
      expense_count: 27,
      expense_total: "1000.00",
      transaction_count: 27,
      months: [
        {
          key: "2024-12",
          label: "December 2024",
          expense_count: 27,
          expense_total: "1000.00",
          transaction_count: 27,
          debit_total: "-1000.00",
          credit_total: "0.00",
        },
      ],
    },
    {
      year: 2025,
      expense_count: 32,
      expense_total: "2000.00",
      transaction_count: 33,
      months: [
        {
          key: "2025-01",
          label: "January 2025",
          expense_count: 32,
          expense_total: "2000.00",
          transaction_count: 33,
          debit_total: "-2100.00",
          credit_total: "100.00",
        },
      ],
    },
  ],
};

const JANUARY = {
  key: "2025-01",
  label: "January 2025",
  expense_total: "12.34",
  debit_total: "-12.34",
  credit_total: "0.00",
  expenses: [
    {
      date: "2025-01-03",
      description: "<b>Kroger</b>",
      category: "Personal",
      method: "CARD",
      human_verified: true,
      amount: "12.34",
    },
  ],
  transactions: [
    {
      date: "2025-01-03",
      description: "KROGER #123",
      type: "DEBIT",
      category: "",
      account: "••1234",
      amount: "-12.34",
    },
  ],
};

function setup(responses) {
  const doc = new FakeDocument();
  const nav = doc.createElement("nav");
  const view = doc.createElement("div");
  const asked = [];
  const http = {
    getJSON: async (url) => {
      asked.push(url);
      const r = responses(url);
      if (r instanceof Error) throw r;
      return r;
    },
  };
  const activated = [];
  const controller = new EgFinanceController({
    http,
    nav,
    view,
    doc,
    activateView: (id) => activated.push(id),
  });
  return { controller, nav, view, asked, activated };
}

const texts = (els) => els.map((e) => e.textContent);

describe("EgFinanceController", () => {
  test("open builds a tab per year and shows the latest year's months", async () => {
    const { controller, nav, view, activated } = setup(() => MONTHS);

    await controller.open();

    const years = nav.querySelectorAll(".tab.eg-year-tab");
    expect(texts(years)).toEqual(["2024", "2025"]);
    expect(years[1].classList.contains("active")).toBe(true);
    expect(texts(nav.querySelectorAll(".tab.month-tab"))).toEqual([
      "January 2025",
    ]);
    expect(view.querySelector("h2").textContent).toBe("EG Finances — 2025");
    const cells = texts(view.querySelectorAll("td"));
    expect(cells).toContain("All of 2025");
    expect(cells).toContain("-2100.00");
    expect(activated).toContain("eg-finance");
  });

  test("a year tab swaps the month tabs", async () => {
    const { controller, nav, view } = setup(() => MONTHS);
    await controller.open();

    nav.querySelectorAll(".tab.eg-year-tab")[0].click();

    expect(texts(nav.querySelectorAll(".tab.month-tab"))).toEqual([
      "December 2024",
    ]);
    expect(view.querySelector("h2").textContent).toBe("EG Finances — 2024");
  });

  test("a month tab shows its expenses and bank rows as text", async () => {
    const { controller, nav, view, asked } = setup((url) =>
      url.includes("month?") ? JANUARY : MONTHS,
    );
    await controller.open();

    await controller.openMonth("2025-01");

    expect(asked).toContain("/api/eg-finance/month?month=2025-01");
    expect(
      nav.querySelector(".tab.month-tab").classList.contains("active"),
    ).toBe(true);
    const tables = view.querySelectorAll("table");
    expect(tables.length).toBe(2);
    expect(texts(view.querySelectorAll("h2"))).toContain(
      "Verified Transactions",
    );
    const cells = texts(view.querySelectorAll("td"));
    expect(cells).toContain("<b>Kroger</b>"); // text, never parsed as HTML
    expect(cells).toContain("KROGER #123");
    expect(cells).toContain("-$12.34");
    expect(cells).toContain("yes");
    expect(view.innerHTML).toBe("");
  });

  test("Verified Transactions uses the shared report presentation contract", async () => {
    const { controller, view } = setup((url) =>
      url.includes("month?") ? JANUARY : MONTHS,
    );
    await controller.open();
    await controller.openMonth("2025-01");

    const table = view.querySelector("#eg-verified-transactions");
    expect(table.classList.contains("verified-transactions-table")).toBe(true);
    expect(texts(table.querySelectorAll("th"))).toEqual([
      "Description",
      "Amount",
      "Date",
      "Category",
    ]);
    expect(table.querySelector("td.number").textContent).toBe("-$12.34");
  });

  test("January renders the four bank tabs in report order", async () => {
    const { controller, nav } = setup((url) =>
      url.includes("month?") ? JANUARY : MONTHS,
    );
    await controller.open();
    await controller.openMonth("2025-01");

    expect(texts(nav.querySelectorAll(".tab.eg-bank-tab"))).toEqual([
      "Unassigned",
    ]);
    expect(
      nav.querySelector(".tab.eg-bank-tab").classList.contains("active"),
    ).toBe(true);
  });

  test("changing year removes bank tabs from the previous month", async () => {
    const { controller, nav } = setup((url) =>
      url.includes("month?") ? JANUARY : MONTHS,
    );
    await controller.open();
    await controller.openMonth("2025-01");
    nav.querySelectorAll(".tab.eg-year-tab")[0].click();

    expect(nav.querySelectorAll(".tab.eg-bank-tab").length).toBe(0);
  });

  test("bank rows are grey Uncategorized rows until a category is set", async () => {
    const { controller, view } = setup((url) =>
      url.includes("month?") ? JANUARY : MONTHS,
    );
    await controller.open();

    await controller.openMonth("2025-01");

    const tr = view.querySelector("tr[data-transaction-id]");
    expect(tr.style.background).toBe("#BFBFBF");
    expect(tr.dataset.category).toBe("Uncategorized");
    expect(tr.querySelector(".eg-vt-category").textContent).toBe(
      "Uncategorized",
    );
  });

  test("renders only attributed bank tabs and puts unknown banks in Unassigned", async () => {
    const mixed = {
      ...JANUARY,
      transactions: [
        {
          id: 1,
          date: "2025-01-01",
          description: "A",
          amount: "-1",
          bank: "Chase",
        },
        {
          id: 2,
          date: "2025-01-02",
          description: "B",
          amount: "-2",
          bank: "Mystery Bank",
        },
        { id: 3, date: "2025-01-03", description: "C", amount: "-3", bank: "" },
      ],
    };
    const { controller, nav, view } = setup((url) =>
      url.includes("month?") ? mixed : MONTHS,
    );
    await controller.open();
    await controller.openMonth("2025-01");

    expect(texts(nav.querySelectorAll(".tab.eg-bank-tab"))).toEqual([
      "Chase",
      "Unassigned",
    ]);
    expect(view.querySelectorAll("tr[data-transaction-id]").length).toBe(2);
    nav.querySelectorAll(".tab.eg-bank-tab")[0].click();
    expect(view.querySelectorAll("tr[data-transaction-id]").length).toBe(1);
  });

  test("a server error is shown, not swallowed", async () => {
    const { controller, view, nav } = setup(() => ({
      years: [],
      error: "Access denied",
    }));

    await controller.open();

    const err = view.querySelector(".eg-finance-error");
    expect(err.textContent).toContain("Access denied");
    expect(nav.querySelectorAll(".tab.eg-year-tab").length).toBe(0);
  });

  test("a failed fetch is shown", async () => {
    const { controller, view } = setup(() => new Error("offline"));

    await controller.open();

    expect(view.querySelector(".eg-finance-error").textContent).toContain(
      "offline",
    );
  });

  test("empty books say so", async () => {
    const { controller, view } = setup(() => ({ years: [] }));

    await controller.open();

    expect(view.querySelector(".eg-finance-note").textContent).toContain(
      "no records",
    );
  });

  test("a slow month answer does not overwrite a newer choice", async () => {
    let release;
    const slow = new Promise((r) => {
      release = r;
    });
    const { controller, view } = setup((url) => {
      if (url.includes("month=2025-01")) return slow;
      if (url.includes("month=2024-12"))
        return { ...JANUARY, label: "December 2024" };
      return MONTHS;
    });
    await controller.open();

    const first = controller.openMonth("2025-01");
    await controller.openMonth("2024-12");
    release(JANUARY);
    await first;

    expect(view.querySelector("h2").textContent).toBe(
      "EG Finances — December 2024",
    );
  });
});
