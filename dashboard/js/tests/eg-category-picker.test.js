import { describe, expect, test } from "bun:test";
import { EgCategoryPicker } from "../implementation/eg-category-picker.js";
import { EgFinanceController } from "../implementation/eg-finance-controller.js";
import { FakeDocument } from "./_fake-dom.js";

const MONTHS = {
  years: [
    {
      year: 2025,
      expense_count: 1,
      expense_total: "13.69",
      transaction_count: 1,
      months: [
        {
          key: "2025-01",
          label: "January 2025",
          expense_count: 1,
          expense_total: "13.69",
          transaction_count: 1,
          debit_total: "-13.69",
          credit_total: "0.00",
        },
      ],
    },
  ],
};

const JANUARY = {
  key: "2025-01",
  label: "January 2025",
  expense_total: "13.69",
  debit_total: "-13.69",
  credit_total: "0.00",
  expenses: [
    {
      id: 592,
      date: "2025-01-02",
      description: "PANERA BREAD",
      category: "Personal",
      method: "OTHER",
      human_verified: false,
      amount: "13.69",
    },
  ],
  transactions: [
    {
      id: 1239,
      date: "2025-01-02",
      description: "<img src=x> PANERA BREAD #203346",
      type: "DEBIT",
      category: "",
      account: "",
      amount: "-13.69",
      suggested_vendor_key: "panera_bread",
    },
  ],
};

const CATEGORIES = {
  categories: [
    {
      name: "Food & Hospitality",
      category_id: 130,
      cls: "cat-food",
      bg: "#FCD5B4",
      fg: "#000000",
    },
    {
      name: "Personal",
      category_id: 3,
      cls: "cat-personal",
      bg: "#948A54",
      fg: "#FFFFFF",
    },
    {
      name: "Uncategorized",
      category_id: null,
      cls: "cat-uncategorized",
      bg: "#BFBFBF",
      fg: "#000000",
    },
  ],
};

const SAVED = {
  ok: true,
  transaction_id: 1239,
  category_id: 130,
  category: "Food & Hospitality",
  cls: "cat-food",
  bg: "#FCD5B4",
  fg: "#000000",
  expense_id: 592,
  expense_note: "",
  vendor_key: "panera_bread",
  vendor_saved: true,
  vendor_note: "",
};

function setup({
  post = async () => SAVED,
  categories = () => CATEGORIES,
} = {}) {
  const doc = new FakeDocument();
  const host = doc.createElement("div");
  const nav = doc.createElement("nav");
  const view = doc.createElement("div");
  const posted = [];
  const http = {
    getJSON: async (url) => {
      if (url.includes("categories")) {
        const r = categories();
        if (r instanceof Error) throw r;
        return r;
      }
      return url.includes("month?") ? JANUARY : MONTHS;
    },
    postJSON: async (url, body) => {
      posted.push({ url, body });
      return post(url, body);
    },
  };
  const picker = new EgCategoryPicker({ http, doc, host });
  const controller = new EgFinanceController({
    http,
    nav,
    view,
    doc,
    activateView: () => {},
    picker,
  });
  return { controller, picker, host, view, posted };
}

async function openRow(ctx) {
  await ctx.controller.open();
  await ctx.controller.openMonth("2025-01");
  const tr = ctx.view.querySelector("tr[data-transaction-id]");
  tr.click();
  return tr;
}

const squares = (host) => host.querySelectorAll(".cp-square");
const square = (host, name) =>
  squares(host).find((b) => b.dataset.category === name);

describe("EgCategoryPicker", () => {
  test("a row click opens Set Category with a square per category and the suggested key", async () => {
    const ctx = setup();
    await openRow(ctx);

    expect(ctx.picker.isOpen).toBe(true);
    expect(
      ctx.host.querySelector("#eg-category-picker-title").textContent,
    ).toBe("Set Category");
    expect(squares(ctx.host).map((b) => b.textContent)).toEqual([
      "Food & Hospitality",
      "Personal",
      "Uncategorized",
    ]);
    expect(
      square(ctx.host, "Uncategorized").classList.contains("current"),
    ).toBe(true);
    expect(ctx.host.querySelector(".cp-vendor-key").value).toBe("panera_bread");
    const target = ctx.host.querySelector(".cp-target").textContent;
    expect(target).toContain("<img src=x> PANERA BREAD"); // text, never HTML
    expect(target).toContain("-$13.69");
  });

  test("a statement debit that is only an expense posts its expense id", async () => {
    const ctx = setup();
    const row = {
      id: null,
      expense_id: 77,
      date: "2025-02-04",
      amount: "-12.00",
      description: "MADE UP DEBIT",
      vendor: "",
      suggested_vendor_key: "",
    };
    await ctx.controller.open();
    ctx.picker.open(row, null);
    await ctx.picker.pick(CATEGORIES.categories[0]);

    expect(ctx.posted[0].body.expense_id).toBe(77);
    expect("transaction_id" in ctx.posted[0].body).toBe(false);
  });

  test("a pick posts only to EG's endpoint, repaints the row and closes", async () => {
    const ctx = setup();
    const tr = await openRow(ctx);

    await ctx.picker.pick(CATEGORIES.categories[0]);

    expect(ctx.posted).toEqual([
      {
        url: "/api/eg-finance/set-category",
        body: {
          transaction_id: 1239,
          reporting_category: "Food & Hospitality",
          vendor_key: "panera_bread",
        },
      },
    ]);
    expect(tr.style.background).toBe("#FCD5B4");
    expect(tr.querySelector("td").style.background).toBe("#FCD5B4");
    expect(tr.querySelector(".eg-vt-category").textContent).toBe(
      "Food & Hospitality",
    );
    expect(ctx.picker.isOpen).toBe(false);
    const expenseRow = ctx.view
      .querySelectorAll("tr")
      .find((r) => r.dataset.expenseId === "592");
    expect(expenseRow.querySelector(".eg-expense-category").textContent).toBe(
      "Food & Hospitality",
    );
  });

  test("a square click sends the edited vendor key", async () => {
    const ctx = setup();
    await openRow(ctx);
    ctx.host.querySelector(".cp-vendor-key").value = "  panera  ";

    square(ctx.host, "Personal").click();
    await new Promise((r) => setTimeout(r, 0));

    expect(ctx.posted[0].body.reporting_category).toBe("Personal");
    expect(ctx.posted[0].body.vendor_key).toBe("panera");
  });

  test("Uncategorized sends no vendor key", async () => {
    const ctx = setup({
      post: async () => ({
        ...SAVED,
        category: "Uncategorized",
        category_id: null,
        bg: "#BFBFBF",
        vendor_saved: false,
        vendor_key: "",
      }),
    });
    await openRow(ctx);

    await ctx.picker.pick(CATEGORIES.categories[2]);

    expect(ctx.posted[0].body.vendor_key).toBe("");
    expect(ctx.picker.isOpen).toBe(false);
  });

  test("a partial save stays open and says what was not done", async () => {
    const ctx = setup({
      post: async () => ({
        ...SAVED,
        expense_id: null,
        expense_note:
          "No single expense matched, so only the bank row was set.",
      }),
    });
    const tr = await openRow(ctx);

    await ctx.picker.pick(CATEGORIES.categories[0]);

    expect(ctx.picker.isOpen).toBe(true);
    expect(tr.style.background).toBe("#FCD5B4");
    const msg = ctx.host.querySelector(".cp-msg");
    expect(msg.textContent).toContain("Saved as Food & Hospitality.");
    expect(msg.textContent).toContain("No single expense matched");
    expect(
      square(ctx.host, "Food & Hospitality").classList.contains("current"),
    ).toBe(true);
  });

  test("a failed save puts the row back and shows the error", async () => {
    const ctx = setup({
      post: async () => {
        throw new Error("HTTP 403 — refusing to write nonprofit_finance");
      },
    });
    const tr = await openRow(ctx);

    await ctx.picker.pick(CATEGORIES.categories[0]);

    expect(tr.style.background).toBe("#BFBFBF");
    expect(tr.dataset.category).toBe("Uncategorized");
    expect(ctx.picker.isOpen).toBe(true);
    const msg = ctx.host.querySelector(".cp-msg");
    expect(msg.textContent).toContain("HTTP 403");
    expect(msg.style.color).toBe("#b91c1c");
  });

  test("Close and × close the dialog without saving", async () => {
    const ctx = setup();
    await openRow(ctx);
    ctx.host.querySelector(".cp-close").click();
    expect(ctx.picker.isOpen).toBe(false);

    ctx.view.querySelector("tr[data-transaction-id]").click();
    ctx.host.querySelector(".cp-titlebar-close").click();
    expect(ctx.picker.isOpen).toBe(false);
    expect(ctx.posted).toEqual([]);
  });

  test("when categories cannot be read the rows say so and do not open", async () => {
    const ctx = setup({ categories: () => new Error("Access denied") });
    await openRow(ctx);

    expect(ctx.picker.isOpen).toBe(false);
    expect(ctx.view.querySelector(".eg-finance-error").textContent).toContain(
      "Access denied",
    );
  });
});
