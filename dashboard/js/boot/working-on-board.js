// Mounts the reviewed priority board above the live request ledger on
// "What We're Working On", and marks each ledger request with its board group.
// It adds its own container and styles, so dashboard.html and the ledger
// renderer stay as they are.

import { WORKING_ON_BOARD } from "../abstract/working-on-board.js";
import {
  boardGroupFor,
  renderWorkingBoard,
} from "../abstract/working-on-board-render.js";

const STYLE = `
.working-board { margin: 12px 0 20px; padding: 12px 16px; border: 1px solid #c8d1dc; border-radius: 8px; background: #fafbfc; color: #111; }
.working-board h3 { margin: 14px 0 4px; }
.working-board .board-item { margin: 10px 0; line-height: 1.45; }
.working-board .board-item p { margin: 4px 0; }
.working-board .board-group { border-left: 4px solid #c8d1dc; padding-left: 12px; margin: 12px 0; }
.working-board .board-broken { border-left-color: #b42318; }
.working-board .board-next { border-left-color: #1f6feb; }
.working-board .board-eg { border-left-color: #b26b00; }
.working-board .board-close { border-left-color: #2e7d32; }
.working-board .board-prompt textarea { width: 100%; font-family: monospace; font-size: 12px; }
.board-badge { margin-left: 8px; padding: 1px 6px; border-radius: 4px; font-size: 11px; font-weight: 600; background: #fff; color: #111; border: 1px solid #888; white-space: nowrap; }
`;

export function mountWorkingOnBoard({
  doc = document,
  win = globalThis,
  wok,
  board = WORKING_ON_BOARD,
}) {
  const body = doc.getElementById?.("working-on-body");
  const section = doc.getElementById?.("working-on");
  if (!body || !section) return null;

  if (!doc.getElementById("working-on-board-style")) {
    const style = doc.createElement("style");
    style.id = "working-on-board-style";
    style.textContent = STYLE;
    doc.head?.appendChild(style);
  }
  const host = doc.createElement("div");
  host.id = "working-on-board";
  host.innerHTML = renderWorkingBoard(board);
  const refresh = section.querySelector('[data-working-on="refresh"]');
  const anchor = refresh?.closest?.("p") || body;
  section.insertBefore(host, anchor);

  host.addEventListener("click", (event) => {
    const button = event.target.closest?.("[data-board-copy]");
    if (!button) return;
    const key = button.getAttribute("data-board-copy");
    const area = host.querySelector(`[data-board-prompt="${key}"]`);
    if (!area) return;
    const done = () => {
      button.textContent = "Copied";
    };
    const fallback = () => {
      area.focus();
      area.select();
      if (doc.execCommand?.("copy")) done();
      else button.textContent = "Select the text and copy it";
    };
    const clip = win.navigator?.clipboard;
    if (clip?.writeText) clip.writeText(area.value).then(done, fallback);
    else fallback();
  });

  // Mark each live ledger request with its board group, after every render.
  const annotate = () => {
    for (const card of body.querySelectorAll?.("[data-request-id]") || []) {
      const summary = card.querySelector(":scope > summary");
      if (!summary || summary.querySelector(".board-badge")) continue;
      const group = boardGroupFor(board, card.getAttribute("data-request-id"));
      const badge = doc.createElement("span");
      badge.className = "board-badge";
      badge.textContent = group
        ? `Board: ${group.label}`
        : "Board: new since review";
      summary.appendChild(badge);
    }
  };
  if (wok && typeof wok.render === "function") {
    const render = wok.render.bind(wok);
    wok.render = () => {
      render();
      annotate();
    };
  }
  return { host, annotate };
}
