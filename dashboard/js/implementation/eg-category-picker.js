/**
 * EgCategoryPicker — the EG Finances tab's "Set Category" dialog.
 *
 * Its look copies the dialog a ROL report's Verified Transactions row opens
 * (XP Luna panel, the row's description • amount • date • category line in the
 * category's own colours, one coloured square per category). Its endpoints do
 * not: the ROL dialog writes nonprofit_finance and repaints ROL's report.html,
 * so this one talks only to /api/eg-finance/set-category, which writes EG's own
 * books (finance/eg_categorize.py) and EG's own vendor-key yaml.
 *
 * Added to the ROL dialog: a Vendor key field, prefilled with the server's
 * suggestion, saved with the pick, because building EG's vendor-key file one
 * click at a time is what this dialog is for. Left out for now: Notes, Undo,
 * Ask Mazda and the receipt/statement buttons -- their ROL endpoints write or
 * read the ROL books.
 *
 * Same as the ROL dialog: the row is repainted before the round trip and put
 * back if the save fails; a clean save closes the dialog, a partial one (no
 * expense matched, or the vendor key not written) stays open and says so.
 * Every piece of text is set as textContent.
 */

export const UNCATEGORIZED = {
  name: "Uncategorized",
  category_id: null,
  cls: "cat-uncategorized",
  bg: "#BFBFBF",
  fg: "#000000",
};

const MSG_COLORS = {
  info: "#6b7280",
  ok: "#166534",
  warn: "#b45309",
  error: "#b91c1c",
};

export function paintRow(tr, category) {
  tr.style.background = category.bg;
  tr.style.color = category.fg;
  tr.querySelectorAll?.("td").forEach((cell) => {
    cell.style.background = category.bg;
    cell.style.color = category.fg;
  });
  tr.dataset.category = category.name;
  tr.dataset.cls = category.cls;
  const cell = tr.querySelector?.(".eg-vt-category");
  if (cell) cell.textContent = category.name;
}

export class EgCategoryPicker {
  constructor({
    http,
    doc = globalThis.document,
    host = doc?.body,
    endpoint = "/api/eg-finance/set-category",
  }) {
    this._http = http;
    this._doc = doc;
    this._host = host;
    this._endpoint = endpoint;
    this._categories = [];
    this._row = null;
    this._tr = null;
    this._onSaved = null;
    this._busy = false;
    this._build();
  }

  setCategories(categories) {
    const list = Array.isArray(categories) ? categories : [];
    this._categories = list.some((c) => c.name === UNCATEGORIZED.name)
      ? list
      : [...list, UNCATEGORIZED];
  }

  get element() {
    return this._modal;
  }

  get isOpen() {
    return this._modal.classList.contains("open");
  }

  /** Open for one bank row: `row` is the month detail's transaction, `tr` its table row. */
  open(row, tr, onSaved = () => {}) {
    this._row = row;
    this._tr = tr;
    this._onSaved = onSaved;
    this._vendorInput.value =
      tr?.dataset?.vendorKey || row.suggested_vendor_key || "";
    this._message("");
    this._renderTarget(this._current());
    this._renderSquares();
    this._modal.classList.add("open");
  }

  close() {
    this._modal.classList.remove("open");
    this._row = null;
    this._tr = null;
  }

  async pick(category) {
    if (!this._row || this._busy) return;
    const row = this._row;
    const tr = this._tr;
    const previous = this._current();
    const vendorKey = String(this._vendorInput.value || "").trim();
    this._busy = true;
    this._setDisabled(true);
    if (tr) paintRow(tr, category);
    this._renderTarget(category);
    this._message("Saving…", "info");
    let res;
    try {
      res = await this._http.postJSON(this._endpoint, {
        // A statement debit kept only as an expense has no bank row id.
        ...(row.id == null
          ? { expense_id: row.expense_id }
          : { transaction_id: row.id }),
        reporting_category: category.name,
        vendor_key: category.name === UNCATEGORIZED.name ? "" : vendorKey,
      });
      if (!res || !res.ok) throw new Error(res?.error || "Save failed.");
    } catch (err) {
      if (tr) paintRow(tr, previous);
      this._renderTarget(previous);
      this._message(err?.message || String(err), "error");
      this._busy = false;
      this._setDisabled(false);
      return;
    }
    this._busy = false;
    this._setDisabled(false);
    const saved = {
      name: res.category,
      category_id: res.category_id,
      cls: res.cls,
      bg: res.bg,
      fg: res.fg,
    };
    if (tr) {
      paintRow(tr, saved);
      if (res.vendor_saved) tr.dataset.vendorKey = res.vendor_key;
    }
    row.category = saved.name;
    row.category_id = saved.category_id;
    this._onSaved?.(res, row);
    const keyWanted = saved.category_id !== null && vendorKey;
    if (res.expense_id !== null && (res.vendor_saved || !keyWanted)) {
      this.close();
      return;
    }
    this._renderTarget(saved);
    this._renderSquares();
    const notes = [res.expense_note, res.vendor_note].filter(Boolean).join(" ");
    this._message(`Saved as ${saved.name}. ${notes}`, "warn");
  }

  // ── internals ────────────────────────────────────────────────────────────

  _current() {
    const name =
      this._tr?.dataset?.category || this._row?.category || UNCATEGORIZED.name;
    return (
      this._categories.find((c) => c.name === name) ||
      (this._row && this._row.bg
        ? { name, cls: this._row.cls, bg: this._row.bg, fg: this._row.fg }
        : UNCATEGORIZED)
    );
  }

  _el(tag, className, text) {
    const e = this._doc.createElement(tag);
    if (className) e.className = className;
    if (text !== undefined) e.textContent = text;
    return e;
  }

  _build() {
    const modal = this._el("div", "eg-category-picker");
    modal.id = "eg-category-picker";
    modal.setAttribute("role", "dialog");
    modal.setAttribute("aria-modal", "true");
    modal.setAttribute("aria-labelledby", "eg-category-picker-title");
    const panel = this._el("div", "cp-panel");

    const bar = this._el("div", "cp-titlebar");
    const title = this._el("h3", "", "Set Category");
    title.id = "eg-category-picker-title";
    const x = this._el("button", "cp-titlebar-close", "×");
    x.type = "button";
    x.setAttribute("aria-label", "Close Set Category dialog");
    x.addEventListener("click", () => this.close());
    bar.append(title, x);

    const head = this._el("div", "cp-head");
    this._target = this._el("p", "cp-target");
    head.appendChild(this._target);

    const vendor = this._el("div", "cp-vendor");
    const label = this._el("label", "cp-vendor-label", "Vendor key");
    label.setAttribute("for", "eg-category-picker-vendor");
    this._vendorInput = this._el("input", "cp-vendor-key");
    this._vendorInput.id = "eg-category-picker-vendor";
    this._vendorInput.type = "text";
    this._vendorInput.setAttribute("spellcheck", "false");
    this._vendorInput.setAttribute("autocomplete", "off");
    const hint = this._el(
      "span",
      "cp-vendor-hint",
      "Saved to EG's vendor key file with the category you pick. Lower-case letters, digits and _.",
    );
    vendor.append(label, this._vendorInput, hint);

    this._list = this._el("div", "cp-list");

    const foot = this._el("div", "cp-foot");
    this._msg = this._el("span", "cp-msg");
    const actions = this._el("div", "cp-dialog-actions");
    const close = this._el("button", "cp-close", "Close this Dialog");
    close.type = "button";
    close.addEventListener("click", () => this.close());
    actions.appendChild(close);
    foot.append(this._msg, actions);

    panel.append(bar, head, vendor, this._list, foot);
    modal.appendChild(panel);
    modal.addEventListener("click", (e) => {
      if (e?.target === modal) this.close();
    });
    this._modal = modal;
    this._host?.appendChild(modal);
  }

  _renderTarget(category) {
    const row = this._row || {};
    this._target.textContent = [
      row.description || "",
      row.amount || "",
      row.date || "",
      category.name,
    ].join("  •  ");
    this._target.style.background = category.bg;
    this._target.style.color = category.fg;
  }

  _renderSquares() {
    this._list.innerHTML = "";
    const current = this._current().name;
    for (const cat of this._categories) {
      const b = this._el("button", "cp-square", cat.name);
      b.type = "button";
      b.style.background = cat.bg;
      b.style.color = cat.fg;
      b.dataset.category = cat.name;
      if (cat.name === current) b.classList.add("current");
      b.addEventListener("click", () => this.pick(cat));
      this._list.appendChild(b);
    }
  }

  _setDisabled(disabled) {
    this._list.querySelectorAll(".cp-square").forEach((b) => {
      b.disabled = disabled;
    });
    this._vendorInput.disabled = disabled;
  }

  _message(text, kind = "info") {
    this._msg.textContent = text;
    this._msg.style.color = MSG_COLORS[kind] || MSG_COLORS.info;
  }
}
