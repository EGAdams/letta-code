import {
  markReviewed,
  readReviewedIds,
  writeReviewedIds,
} from "../abstract/recent-transaction-review.interface.js";

/** Adds persistent, browser-local review state to the Recent Transactions table. */
export class RecentTransactionReview {
  constructor({
    table,
    storage = globalThis.localStorage,
    doc = globalThis.document,
  }) {
    if (!table) throw new TypeError("RecentTransactionReview requires a table");
    this.table = table;
    this.storage = storage;
    this.doc = doc;
    this.reviewedIds = readReviewedIds(storage);
  }

  mount() {
    this._rows().forEach((row) => {
      this._paint(row);
    });
    this.table.addEventListener(
      "click",
      (event) => {
        const row = event.target?.closest?.("tr[data-expense-id]");
        if (row) this.review(row);
      },
      true,
    );
    const button = this.doc.createElement("button");
    button.type = "button";
    button.className = "review-new-transactions";
    button.textContent = "Mark all transactions as reviewed";
    button.addEventListener("click", () => this.reviewAll());
    this.table.parentElement?.insertBefore(button, this.table);
    return this;
  }

  review(row) {
    const id = row?.dataset?.expenseId;
    if (!id || this.reviewedIds.has(String(id))) return;
    this.reviewedIds = markReviewed(this.reviewedIds, id);
    writeReviewedIds(this.storage, this.reviewedIds);
    this._paint(row);
  }

  reviewAll() {
    this._rows().forEach((row) => {
      this.reviewedIds = markReviewed(this.reviewedIds, row.dataset.expenseId);
      this._paint(row);
    });
    writeReviewedIds(this.storage, this.reviewedIds);
  }

  _rows() {
    return Array.from(this.table.querySelectorAll("tr[data-expense-id]"));
  }

  _paint(row) {
    const isNew = !this.reviewedIds.has(String(row.dataset.expenseId));
    row.classList.toggle("new-since-review", isNew);
    row.dataset.newSinceReview = String(isNew);
    row.setAttribute?.(
      "aria-label",
      isNew ? "New since last review" : "Reviewed",
    );
  }
}

const table = globalThis.document?.getElementById("verified-transactions");
if (table) new RecentTransactionReview({ table }).mount();
