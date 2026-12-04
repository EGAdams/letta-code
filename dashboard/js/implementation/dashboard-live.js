// dashboard-live.js — one WebSocket per page (/api/live) that says which topics
// just changed. A page part listens with on(topic, read) and reads its own
// endpoint; its timer stays only as a slow fallback while covers(topic) is true.
// Every (re)connection reads everything once, so nothing missed stays missed.

const FIRST_RETRY_MS = 1000;
const LAST_RETRY_MS = 30000;

export function createLiveChannel({ win, url = "/api/live" }) {
  const readers = new Map(); // topic -> Set of functions
  let offered = new Set();
  let retry = FIRST_RETRY_MS;

  const announce = (topics) => {
    for (const topic of topics)
      for (const read of readers.get(topic) || []) read();
  };

  const connect = () => {
    const { protocol, host } = win.location;
    const socket = new win.WebSocket(
      `${protocol === "https:" ? "wss" : "ws"}://${host}${url}`,
    );
    socket.onmessage = ({ data }) => {
      const message = JSON.parse(data);
      if (message.type === "hello") {
        offered = new Set(message.topics);
        retry = FIRST_RETRY_MS;
      }
      announce(message.topics);
    };
    socket.onclose = () => {
      offered = new Set();
      win.setTimeout(connect, retry);
      retry = Math.min(retry * 2, LAST_RETRY_MS);
    };
  };
  connect();

  return {
    covers: (topic) => offered.has(topic),
    on(topic, read) {
      if (!readers.has(topic)) readers.set(topic, new Set());
      readers.get(topic).add(read);
      if (offered.has(topic)) read();
      return () => readers.get(topic).delete(read);
    },
  };
}

/** The page's one channel, shared by both composition roots. */
export function dashboardLive(win = window) {
  if (!win.dashboardLiveChannel)
    win.dashboardLiveChannel = createLiveChannel({ win });
  return win.dashboardLiveChannel;
}
