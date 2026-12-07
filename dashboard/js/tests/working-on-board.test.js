import { describe, expect, test } from "bun:test";
import { WORKING_ON_BOARD } from "../abstract/working-on-board.js";
import {
  boardGroupFor,
  boardRequestIds,
  renderWorkingBoard,
} from "../abstract/working-on-board-render.js";
import { mountWorkingOnBoard } from "../boot/working-on-board.js";

describe("reviewed priority board", () => {
  test("every group renders, broken first", () => {
    const html = renderWorkingBoard(WORKING_ON_BOARD);
    const keys = [...html.matchAll(/data-board-group="([^"]+)"/g)].map(
      (m) => m[1],
    );
    expect(keys).toEqual(WORKING_ON_BOARD.groups.map((g) => g.key));
    expect(keys[0]).toBe("broken");
  });

  test("no request is on the board twice, and no id prefixes another", () => {
    const ids = boardRequestIds(WORKING_ON_BOARD);
    expect(new Set(ids).size).toBe(ids.length);
    for (const a of ids)
      for (const b of ids) if (a !== b) expect(b.startsWith(a)).toBe(false);
  });

  test("every item with a prompt names who gets it", () => {
    for (const g of WORKING_ON_BOARD.groups)
      for (const item of g.items)
        if (item.prompt) expect(item.prompt_for).toBeTruthy();
  });

  test("text is escaped", () => {
    const html = renderWorkingBoard({
      reviewed_at: "x",
      reviewed_by: "y",
      ledger_open_at_review: 1,
      groups: [
        {
          key: "broken",
          label: "Broken",
          title: "<b>",
          items: [
            {
              title: "<script>",
              why: "a&b",
              owner: "o",
              requests: [],
              prompt_for: "Codex",
              prompt: "</textarea><img>",
            },
          ],
        },
      ],
    });
    expect(html).not.toContain("<script>");
    expect(html).not.toContain("</textarea><img>");
    expect(html).toContain("&lt;/textarea&gt;");
  });

  test("a full ledger id matches its shortened board id", () => {
    const g = boardGroupFor(WORKING_ON_BOARD, "rq_7b79cbdd0000000000000000");
    expect(g?.key).toBe("close");
    expect(boardGroupFor(WORKING_ON_BOARD, "rq_ffffffffffff")).toBeNull();
  });
});

function el(tag) {
  return {
    tag,
    children: [],
    attrs: {},
    textContent: "",
    className: "",
    appendChild(c) {
      this.children.push(c);
    },
    getAttribute(n) {
      return this.attrs[n];
    },
    addEventListener() {},
  };
}

describe("mounting", () => {
  test("ledger cards get their board group after each render", () => {
    const summaryFor = () => {
      const s = el("summary");
      s.querySelector = () => s.children[0] || null;
      return s;
    };
    const card = (id) => {
      const c = el("details");
      c.attrs["data-request-id"] = id;
      c.summary = summaryFor();
      c.querySelector = () => c.summary;
      return c;
    };
    const cards = [card("rq_7b79cbdd1111"), card("rq_ffffffff2222")];
    const body = { querySelectorAll: () => cards };
    const section = {
      querySelector: () => null,
      insertBefore() {},
    };
    const doc = {
      head: el("head"),
      getElementById: (id) =>
        id === "working-on-body" ? body : id === "working-on" ? section : null,
      createElement: (tag) => el(tag),
    };
    let rendered = 0;
    const wok = {
      render() {
        rendered += 1;
      },
    };
    mountWorkingOnBoard({ doc, wok });
    wok.render();
    wok.render();
    expect(rendered).toBe(2);
    expect(cards[0].summary.children.map((b) => b.textContent)).toEqual([
      "Board: Close",
    ]);
    expect(cards[1].summary.children[0].textContent).toBe(
      "Board: new since review",
    );
  });
});
