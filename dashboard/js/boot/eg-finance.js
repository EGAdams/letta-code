// eg-finance.js — the EG Finances tab: EG Adams' own books (org 3), by year and
// month, read-only. The main-nav binding opens it (EGF.open()); Back returns home.

import { EgFinanceController } from "../implementation/index.js";

export function createEgFinance({ doc = document, http, nav, viewNav }) {
  if (!nav.egFinance) return null;
  const EGF = new EgFinanceController({
    http,
    nav: nav.egFinance,
    view: doc.getElementById("eg-finance-content"),
    doc,
    activateView: viewNav.activateView,
  });
  doc
    .getElementById("btn-back-eg-finance")
    ?.addEventListener("click", () => viewNav.returnToHome(nav.egFinance));
  return EGF;
}
