import { expect, test } from "bun:test";
import { createLiveChannel } from "../implementation/dashboard-live.js";

function setup() {
  const sockets = [];
  const waits = [];
  const win = {
    location: { protocol: "https:", host: "dash.test" },
    setTimeout: (fn, ms) => waits.push({ fn, ms }),
    WebSocket: class {
      constructor(url) {
        this.url = url;
        sockets.push(this);
      }
      say(message) {
        this.onmessage({ data: JSON.stringify(message) });
      }
    },
  };
  return { sockets, waits, live: createLiveChannel({ win }) };
}

test("a change reaches only the part that listens for it", () => {
  const { sockets, live } = setup();
  const read = [];
  live.on("notes", () => read.push("notes"));
  live.on("worker", () => read.push("worker"));
  expect(sockets[0].url).toBe("wss://dash.test/api/live");
  expect(live.covers("notes")).toBe(false);
  sockets[0].say({ type: "hello", topics: ["notes", "worker"] });
  expect(live.covers("notes")).toBe(true);
  sockets[0].say({ type: "changed", topics: ["worker"] });
  expect(read).toEqual(["notes", "worker", "worker"]);
});

test("a lost connection falls back, reconnects and reads everything again", () => {
  const { sockets, waits, live } = setup();
  let reads = 0;
  live.on("notes", () => {
    reads += 1;
  });
  sockets[0].say({ type: "hello", topics: ["notes"] });
  sockets[0].onclose();
  expect(live.covers("notes")).toBe(false);
  expect(waits[0].ms).toBe(1000);
  waits[0].fn();
  sockets[1].say({ type: "hello", topics: ["notes"] });
  expect(reads).toBe(2);
});
