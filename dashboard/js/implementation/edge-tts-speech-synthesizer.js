import { BrowserSpeechSynthesizer } from "./browser-speech-synthesizer.js";

/**
 * EdgeTtsSpeechSynthesizer — the agents' "new voice": server-side edge-tts
 * (`POST /api/tts`, voice en-GB-SoniaNeural — the same voice the pickle_cpp
 * scoreboard announcements use) played through an `Audio` element.
 *
 * GoF: Decorator over the BrowserSpeechSynthesizer facade — same surface
 * (`supported` / `speak(text, agentName)` / `cancel()` / `bindVoiceChanges()`),
 * but `speak` is deliberately server-only. A failed request or blocked audio
 * playback stays silent instead of substituting the browser's robotic local
 * voice for the configured edge-tts identity. The cancel-before-speak
 * "replies never overlap" policy is preserved via a generation counter:
 * a newer speak() or cancel() invalidates any in-flight fetch/playback.
 *
 * `fetchFn` and `audioFactory` are injected so tests never touch the network
 * or real audio output.
 */
export class EdgeTtsSpeechSynthesizer extends BrowserSpeechSynthesizer {
  /**
   * @param {Window|object} [win] supplies fetch, Audio, and URL browser APIs.
   * @param {object} [opts]
   * @param {typeof fetch} [opts.fetchFn]
   * @param {(url:string)=>{play:Function,pause:Function}} [opts.audioFactory]
   * @param {string|null} [opts.voice] edge-tts voice override (null = server default).
   */
  constructor(win = globalThis, opts = {}) {
    super(win);
    this._win = win;
    this._fetchFn = opts.fetchFn || win?.fetch?.bind(win) || null;
    this._audioFactory =
      opts.audioFactory ||
      (typeof win?.Audio === "function" ? (url) => new win.Audio(url) : null);
    this._voice = opts.voice || null;
    this._agentVoices = new Map();
    this._audio = null;
    this._audioUrl = null;
    this._generation = 0;
    this._lastError = null;
    this._finishPlayback = null;
    this._prepared = new Map();
  }

  /**
   * Why the most recent speak() produced no audio (e.g. a mobile browser's
   * autoplay policy rejecting `audio.play()`, or `/api/tts` being
   * unreachable). speak() itself never surfaces this — deliberately silent,
   * per the class doc — so a caller that wants to explain a quiet reply to
   * the user reads it after `pending` resolves to null.
   */
  get lastError() {
    return this._lastError;
  }

  /** Change the server-side edge-tts voice used by the next speak(). */
  setVoice(voice, agentName = null) {
    if (agentName) {
      if (voice) this._agentVoices.set(agentName, voice);
      else this._agentVoices.delete(agentName);
      return;
    }
    this._voice = voice || null;
  }

  /** Return the current server-side edge-tts voice override, if any. */
  getVoice(agentName = null) {
    if (agentName && this._agentVoices.has(agentName)) {
      return this._agentVoices.get(agentName);
    }
    return this._voice;
  }

  /** This adapter is supported only when the server-audio path is available. */
  get supported() {
    return !!(this._fetchFn && this._audioFactory);
  }

  /**
   * Speak via the server voice. Returns a
   * A per-utterance token. `pending` resolves when playback starts (or fails),
   * while `finished` settles after audio ends or the token is cancelled.
   */
  speak(text, agentName = null) {
    if (!this.supported) return null;
    const say = this.clean(text);
    if (!say) return null;
    this._stopPlayback();
    const generation = this._generation;
    this._lastError = null;
    let resolveFinished;
    const finished = new Promise((resolve) => {
      resolveFinished = resolve;
    });
    let settled = false;
    const finish = () => {
      if (settled) return;
      settled = true;
      if (this._finishPlayback === finish) this._finishPlayback = null;
      resolveFinished();
    };
    this._finishPlayback = finish;
    const pending = this._speakRemote(say, generation, agentName, finish)
      .catch((e) => {
        if (generation === this._generation) {
          this._lastError = e?.message || String(e);
          this.cancel();
        }
        return null;
      })
      .then((engine) => {
        if (!engine) finish();
        return engine;
      });
    return {
      text: say,
      pending,
      finished,
      cancel: () => {
        if (generation === this._generation) this.cancel();
      },
    };
  }

  /** Stop server audio AND any in-flight fetch/browser speech. */
  cancel() {
    for (const entry of this._prepared.values()) entry.controller.abort();
    this._prepared.clear();
    this._stopPlayback();
  }

  _stopPlayback() {
    this._generation += 1;
    const finish = this._finishPlayback;
    this._finishPlayback = null;
    finish?.();
    if (this._audio) {
      try {
        this._audio.pause();
      } catch {
        // already stopped
      }
      this._audio = null;
    }
    this._releaseUrl();
    if (this._engine) super.cancel();
  }

  async _speakRemote(say, generation, agentName = null, finish = () => {}) {
    if (!this._fetchFn || !this._audioFactory) throw new Error("no server tts");
    const voice = this.getVoice(agentName);
    const key = `${voice || ""}\u0000${say}`;
    const entry = this._audioRequest(say, voice);
    const blob = await entry.promise;
    if (this._prepared.get(key) === entry) this._prepared.delete(key);
    if (generation !== this._generation) return null; // superseded meanwhile
    const URLApi = this._win?.URL || globalThis.URL;
    this._audioUrl = URLApi?.createObjectURL
      ? URLApi.createObjectURL(blob)
      : null;
    const audio = this._audioFactory(this._audioUrl || "");
    this._audio = audio;
    audio.onended = () => {
      if (this._audio === audio) {
        this._audio = null;
        this._releaseUrl();
        finish();
      }
    };
    audio.onerror = audio.onended;
    // Browser-local dashboard speech only. Read again for every clip.
    let volume = 0.5;
    try {
      const value = Number(this._win?.localStorage?.getItem("dashboard.speechVolume"));
      if (value > 0 && value <= 1) volume = value;
    } catch {
      // Storage can be blocked in private browsing.
    }
    try {
      audio.volume = volume;
    } catch {
      // Keep alerts playable on devices that restrict volume changes.
    }
    await audio.play();
    if (generation !== this._generation) return null;
    return "edge-tts";
  }

  /** Prepare audio while the previous sentence plays; never start playback. */
  prefetch(text, agentName = null) {
    const say = this.clean(text);
    if (say && this.supported)
      void this._audioRequest(say, this.getVoice(agentName)).promise.catch(
        () => {},
      );
  }

  _audioRequest(say, voice) {
    const key = `${voice || ""}\u0000${say}`;
    if (this._prepared.has(key)) return this._prepared.get(key);
    const controller = new AbortController();
    const promise = this._fetchFn("/api/tts", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(voice ? { text: say, voice } : { text: say }),
      signal: controller.signal,
    }).then(async (res) => {
      if (!res?.ok || !res.headers?.get?.("content-type")?.startsWith("audio/"))
        throw new Error(
          `tts unavailable (${res ? res.status : "no response"})`,
        );
      return res.blob();
    });
    const entry = { promise, controller };
    this._prepared.set(key, entry);
    void promise.catch(() => {
      if (this._prepared.get(key) === entry) this._prepared.delete(key);
    });
    return entry;
  }

  _releaseUrl() {
    if (!this._audioUrl) return;
    const URLApi = this._win?.URL || globalThis.URL;
    try {
      URLApi?.revokeObjectURL?.(this._audioUrl);
    } catch {
      // best-effort cleanup
    }
    this._audioUrl = null;
  }
}
