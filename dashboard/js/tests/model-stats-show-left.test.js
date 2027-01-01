import { expect, test } from "bun:test";
import { renderModelStats } from "../abstract/model-stats-render.js";

const card = (window) =>
  renderModelStats({ key: "k", label: "l", status: "up", windows: [window] });

test("a show_left row fills with what remains", () => {
  const html = card({ label: "Gemini Pro", used_percent: 25, show_left: true });
  expect(html).toContain("75% left");
  expect(html).toContain("width:75%");
});

test("other rows still fill with what is used", () => {
  const html = card({ label: "weekly", used_percent: 25 });
  expect(html).toContain("width:25%");
  expect(html).not.toContain("left");
});
