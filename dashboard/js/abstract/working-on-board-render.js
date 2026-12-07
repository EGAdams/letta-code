// Renders the reviewed priority board (working-on-board.js) and says which
// board group a live ledger request belongs to. Pure functions: no DOM.
import { TextUtils } from "./text-utils.js";

const esc = TextUtils.esc;

function itemCard(item, index, groupKey) {
  const ids = (item.requests || [])
    .map((id) => `<code>${esc(id)}</code>`)
    .join(" ");
  const prompt = item.prompt
    ? `<details class="board-prompt"><summary>Prompt for ${esc(item.prompt_for || "the agent")}</summary>
        <p><button type="button" data-board-copy="${esc(`${groupKey}-${index}`)}">Copy prompt</button></p>
        <textarea readonly rows="10" data-board-prompt="${esc(`${groupKey}-${index}`)}">${esc(item.prompt)}</textarea>
      </details>`
    : "";
  return `<li class="board-item">
      <strong>${esc(item.title)}</strong>
      <p>${esc(item.why)}</p>
      <p class="am-dim">Who moves it: ${esc(item.owner)}${ids ? ` · Requests: ${ids}` : ""}</p>
      ${prompt}
    </li>`;
}

export function boardRequestIds(board) {
  return (board?.groups || []).flatMap((g) =>
    (g.items || []).flatMap((item) => item.requests || []),
  );
}

// The board stores some ids shortened (rq_ + 8 hex); a prefix identifies them.
export function boardGroupFor(board, requestId) {
  if (!requestId) return null;
  for (const group of board?.groups || [])
    for (const item of group.items || [])
      if ((item.requests || []).some((id) => requestId.startsWith(id)))
        return group;
  return null;
}

export function renderWorkingBoard(board) {
  if (!board?.groups?.length) return "";
  const counts = board.groups
    .map((g) => {
      const n = (g.items || []).reduce(
        (sum, item) => sum + (item.requests || []).length,
        0,
      );
      return `${esc(g.label)} ${n}`;
    })
    .join(" · ");
  const groups = board.groups
    .map((g) => {
      const items = (g.items || [])
        .map((item, i) => itemCard(item, i, g.key))
        .join("");
      return `<section class="board-group board-${esc(g.key)}" data-board-group="${esc(g.key)}">
        <h3>${esc(g.title)}</h3>
        ${g.note ? `<p class="am-dim">${esc(g.note)}</p>` : ""}
        <ol>${items}</ol>
      </section>`;
    })
    .join("");
  const done = (board.done_recently || [])
    .map((line) => `<li>${esc(line)}</li>`)
    .join("");
  return `<section class="working-board" aria-label="Priorities">
    <h3>Priorities, reviewed ${esc(board.reviewed_at)}</h3>
    <p class="am-dim">Reviewed by ${esc(board.reviewed_by)} against the code and the machines, with ${esc(String(board.ledger_open_at_review))} open requests: ${counts}. The live ledger below is the authority and changes on Refresh; each request in it carries its board group.</p>
    ${groups}
    ${done ? `<details class="board-done"><summary>Done recently</summary><ul>${done}</ul></details>` : ""}
  </section>`;
}
