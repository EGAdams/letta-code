// eg-finance.js — the EG Finances tab: EG Adams' own books (org 3), by year and
// month. A bank row opens the Set Category dialog, which writes EG's own books
// only. The main-nav binding opens it (EGF.open()); Back returns home.

import {
  EgCategoryPicker,
  EgFinanceController,
} from "../implementation/index.js";

export function createEgFinance({ doc = document, http, nav, viewNav }) {
  if (!nav.egFinance) return null;
  const EGF = new EgFinanceController({
    http,
    nav: nav.egFinance,
    view: doc.getElementById("eg-finance-content"),
    doc,
    activateView: viewNav.activateView,
    picker: new EgCategoryPicker({ http, doc }),
  });
  doc
    .getElementById("btn-back-eg-finance")
    ?.addEventListener("click", () => viewNav.returnToHome(nav.egFinance));
  return EGF;
}
