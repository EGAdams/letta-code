import { describe, expect, test } from "bun:test";
import { EdgeTtsSpeechSynthesizer } from "../implementation/edge-tts-speech-synthesizer.js";

function fakeAudioFactory() {
  const created = [];
  const factory = (url) => {
    const audio = {
      url,
      played: 0,
      paused: 0,
      onended: null,
      play() {
        this.played += 1;
        return Promise.resolve();
      },
      pause() {
        this.paused += 1;
      },
    };
    created.push(audio);
    return audio;
  };
  return { created, factory };
}

function okAudioResponse() {
  return {
    ok: true,
    status: 200,
    headers: { get: () => "audio/mpeg" },
    blob: () => Promise.resolve(new Blob([new Uint8Array([1, 2, 3])])),
  };
}

function fakeSpeechWindow() {
  const spoken = [];
  class FakeUtterance {
    constructor(text) {
      this.text = text;
    }
  }
  return {
    spoken,
    speechSynthesis: {
      onvoiceschanged: null,
      getVoices: () => [{ lang: "en-US", name: "Google US English" }],
      speak: (u) => spoken.push(u),
      cancel: () => {},
    },
    SpeechSynthesisUtterance: FakeUtterance,
  };
}

describe("EdgeTtsSpeechSynthesizer", () => {
  test("prepares later sentences during playback and reuses their requests", async () => {
    const calls = [];
    const { created, factory } = fakeAudioFactory();
    const speech = new EdgeTtsSpeechSynthesizer(
      {},
      {
        fetchFn: async (_url, opts) => {
          calls.push(JSON.parse(opts.body).text);
          return okAudioResponse();
        },
        audioFactory: factory,
      },
    );
    speech.prefetch("First.", "Toyota");
    speech.prefetch("Second.", "Toyota");
    expect(calls).toEqual(["First.", "Second."]);
    expect(created.length).toBe(0);
    await speech.speak("First.", "Toyota").pending;
    expect(created.length).toBe(1);
    created[0].onended();
    await speech.speak("Second.", "Toyota").pending;
    expect(calls.length).toBe(2);
    expect(created.length).toBe(2);
    speech.cancel();
  });

  test("barge-in aborts all prefetched requests without starting audio", () => {
    const signals = [];
    const { created, factory } = fakeAudioFactory();
    const speech = new EdgeTtsSpeechSynthesizer(
      {},
      {
        fetchFn: (_url, opts) => {
          signals.push(opts.signal);
          return new Promise(() => {});
        },
        audioFactory: factory,
      },
    );
    speech.prefetch("Never play this.");
    speech.prefetch("Or this.");
    speech.cancel();
    expect(signals.length).toBe(2);
    expect(signals.every((signal) => signal.aborted)).toBe(true);
    expect(created.length).toBe(0);
  });

  test("supported via server tts even without Web Speech", () => {
    const { factory } = fakeAudioFactory();
    const s = new EdgeTtsSpeechSynthesizer(
      {},
      { fetchFn: async () => okAudioResponse(), audioFactory: factory },
    );
    expect(s.supported).toBe(true);
  });

  test("unsupported with neither server tts nor Web Speech", () => {
    const s = new EdgeTtsSpeechSynthesizer({});
    expect(s.supported).toBe(false);
    expect(s.speak("hi")).toBeNull();
  });

  test("POSTs cleaned text to /api/tts and plays the returned audio", async () => {
    const calls = [];
    const { created, factory } = fakeAudioFactory();
    const s = new EdgeTtsSpeechSynthesizer(
      {},
      {
        fetchFn: async (url, opts) => {
          calls.push({ url, opts });
          return okAudioResponse();
        },
        audioFactory: factory,
      },
    );
    const token = s.speak("**Hello** there", "Frita");
    expect(token.text).toBe("Hello there"); // markdown stripped
    expect(await token.pending).toBe("edge-tts");
    expect(calls.length).toBe(1);
    expect(calls[0].url).toBe("/api/tts");
    expect(JSON.parse(calls[0].opts.body)).toEqual({ text: "Hello there" });
    expect(created.length).toBe(1);
    expect(created[0].played).toBe(1);
  });

  test("includes the voice override in the request body when set", async () => {
    const calls = [];
    const { factory } = fakeAudioFactory();
    const s = new EdgeTtsSpeechSynthesizer(
      {},
      {
        fetchFn: async (url, opts) => {
          calls.push({ url, opts });
          return okAudioResponse();
        },
        audioFactory: factory,
        voice: "en-GB-SoniaNeural",
      },
    );
    await s.speak("hi").pending;
    expect(JSON.parse(calls[0].opts.body)).toEqual({
      text: "hi",
      voice: "en-GB-SoniaNeural",
    });
  });

  test("setVoice changes the server voice used by the next speak", async () => {
    const calls = [];
    const { factory } = fakeAudioFactory();
    const s = new EdgeTtsSpeechSynthesizer(
      {},
      {
        fetchFn: async (url, opts) => {
          calls.push({ url, opts });
          return okAudioResponse();
        },
        audioFactory: factory,
        voice: "en-US-JennyNeural",
      },
    );
    expect(s.getVoice()).toBe("en-US-JennyNeural");
    s.setVoice("en-US-EmmaNeural");
    await s.speak("hi").pending;
    expect(JSON.parse(calls[0].opts.body)).toEqual({
      text: "hi",
      voice: "en-US-EmmaNeural",
    });
  });

  test("setVoice(null) returns to the server default voice", async () => {
    const calls = [];
    const { factory } = fakeAudioFactory();
    const s = new EdgeTtsSpeechSynthesizer(
      {},
      {
        fetchFn: async (url, opts) => {
          calls.push({ url, opts });
          return okAudioResponse();
        },
        audioFactory: factory,
        voice: "en-US-JennyNeural",
      },
    );
    s.setVoice(null);
    expect(s.getVoice()).toBeNull();
    await s.speak("hi").pending;
    expect(JSON.parse(calls[0].opts.body)).toEqual({ text: "hi" });
  });

  test("agent-specific voices do not change other agents", async () => {
    const calls = [];
    const { factory } = fakeAudioFactory();
    const s = new EdgeTtsSpeechSynthesizer(
      {},
      {
        fetchFn: async (url, opts) => {
          calls.push({ url, opts });
          return okAudioResponse();
        },
        audioFactory: factory,
        voice: "en-GB-SoniaNeural",
      },
    );
    s.setVoice("en-US-JennyNeural", "Frita");
    expect(s.getVoice("Frita")).toBe("en-US-JennyNeural");
    expect(s.getVoice("Mazda")).toBe("en-GB-SoniaNeural");

    await s.speak("hi", "Frita").pending;
    await s.speak("hi", "Mazda").pending;
    expect(JSON.parse(calls[0].opts.body).voice).toBe("en-US-JennyNeural");
    expect(JSON.parse(calls[1].opts.body).voice).toBe("en-GB-SoniaNeural");
  });

  test("does not substitute a browser voice when the server replies non-audio", async () => {
    const win = fakeSpeechWindow();
    const { factory } = fakeAudioFactory();
    const s = new EdgeTtsSpeechSynthesizer(win, {
      fetchFn: async () => ({
        ok: true,
        status: 200,
        headers: { get: () => "application/json" },
        blob: () => Promise.resolve(new Blob([])),
      }),
      audioFactory: factory,
    });
    const token = s.speak("hello");
    expect(await token.pending).toBeNull();
    expect(win.spoken.length).toBe(0);
  });

  test("does not substitute a browser voice when fetch rejects", async () => {
    const win = fakeSpeechWindow();
    const { factory } = fakeAudioFactory();
    const s = new EdgeTtsSpeechSynthesizer(win, {
      fetchFn: async () => {
        throw new Error("network down");
      },
      audioFactory: factory,
    });
    expect(await s.speak("hello").pending).toBeNull();
    expect(win.spoken.length).toBe(0);
  });

  test("does not substitute a browser voice when Sonia playback is blocked", async () => {
    const win = fakeSpeechWindow();
    const s = new EdgeTtsSpeechSynthesizer(win, {
      fetchFn: async () => okAudioResponse(),
      audioFactory: () => ({
        play: () => Promise.reject(new Error("autoplay blocked")),
        pause: () => {},
      }),
    });
    const token = s.speak("hello", "Mazda");
    expect(await token.pending).toBeNull();
    await token.finished;
    expect(s.lastError).toBe("autoplay blocked");
    expect(win.spoken.length).toBe(0);
  });

  test("cancel stops current audio and a newer speak supersedes an in-flight one", async () => {
    const { created, factory } = fakeAudioFactory();
    let release;
    const gate = new Promise((resolve) => {
      release = resolve;
    });
    const s = new EdgeTtsSpeechSynthesizer(
      {},
      {
        fetchFn: async () => {
          await gate;
          return okAudioResponse();
        },
        audioFactory: factory,
      },
    );
    const first = s.speak("first");
    s.cancel(); // supersedes the in-flight fetch
    release();
    expect(await first.pending).toBeNull(); // never played, no fallback either
    expect(created.length).toBe(0);
  });

  test("speak cancels prior playing audio (replies never overlap)", async () => {
    const { created, factory } = fakeAudioFactory();
    const s = new EdgeTtsSpeechSynthesizer(
      {},
      { fetchFn: async () => okAudioResponse(), audioFactory: factory },
    );
    await s.speak("one").pending;
    await s.speak("two").pending;
    expect(created.length).toBe(2);
    expect(created[0].paused).toBe(1);
    expect(created[1].played).toBe(1);
  });

  test("playback finishes on audio end, after play has started", async () => {
    const { created, factory } = fakeAudioFactory();
    const s = new EdgeTtsSpeechSynthesizer(
      {},
      { fetchFn: async () => okAudioResponse(), audioFactory: factory },
    );
    const token = s.speak("one");
    await token.pending;
    let finished = false;
    token.finished.then(() => {
      finished = true;
    });
    await Promise.resolve();
    expect(finished).toBe(false);
    created[0].onended();
    await token.finished;
    expect(finished).toBe(true);
  });

  test("a token cancels only its own audio and settles when cancelled", async () => {
    const { created, factory } = fakeAudioFactory();
    const s = new EdgeTtsSpeechSynthesizer(
      {},
      { fetchFn: async () => okAudioResponse(), audioFactory: factory },
    );
    const first = s.speak("one");
    await first.pending;
    const second = s.speak("two");
    await second.pending;
    first.cancel();
    expect(created[1].paused).toBe(0);
    second.cancel();
    second.cancel();
    await second.finished;
    expect(created[1].paused).toBe(1);
  });

  test("cancel during a pending fetch settles playback and prevents audio creation", async () => {
    const { created, factory } = fakeAudioFactory();
    let release;
    const gate = new Promise((resolve) => {
      release = resolve;
    });
    const s = new EdgeTtsSpeechSynthesizer(
      {},
      {
        fetchFn: async () => {
          await gate;
          return okAudioResponse();
        },
        audioFactory: factory,
      },
    );
    const token = s.speak("one");
    token.cancel();
    await token.finished;
    release();
    expect(await token.pending).toBeNull();
    expect(created).toHaveLength(0);
  });

  test("cancel while audio.play is pending cannot report a late start", async () => {
    let releasePlay;
    let audio;
    let audioCreated;
    const created = new Promise((resolve) => {
      audioCreated = resolve;
    });
    const s = new EdgeTtsSpeechSynthesizer(
      {},
      {
        fetchFn: async () => okAudioResponse(),
        audioFactory: () => {
          audio = {
            paused: 0,
            play: () =>
              new Promise((resolve) => {
                releasePlay = resolve;
              }),
            pause() {
              this.paused += 1;
            },
          };
          audioCreated();
          return audio;
        },
      },
    );
    const token = s.speak("one");
    await created;
    token.cancel();
    await token.finished;
    releasePlay();
    expect(await token.pending).toBeNull();
    expect(audio.paused).toBe(1);
  });
});

test("dashboard speech reads independent volume before each clip and rejects mute", async () => {
  const levels = [];
  let setting;
  const win = {
    localStorage: {
      getItem(key) {
        if (setting === "blocked") throw new Error("storage unavailable");
        return key === "dashboard.speechVolume" ? setting : null;
      },
    },
  };
  const speech = new EdgeTtsSpeechSynthesizer(win, {
    fetchFn: async () => okAudioResponse(),
    audioFactory: () => ({
      play() { levels.push(this.volume); },
      pause() {},
    }),
  });
  for (setting of [null, "0.35", "1", "0", "-1", "2", "bad", "blocked"]) {
    await speech.speak("Alert").pending;
  }
  speech.cancel();
  expect(levels).toEqual([0.5, 0.35, 1, 0.5, 0.5, 0.5, 0.5, 0.5]);
});
