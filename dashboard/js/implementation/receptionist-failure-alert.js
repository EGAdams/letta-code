/**
 * ReceptionistFailureAlert — polls /api/receptionist-alerts (10s) and raises
 * one red card per task Toyota or Sydney sent through the post office that
 * FAILED: a plan Opus never wrote, a build Sonnet never ran, an errand the
 * mechanic never did. Those failures used to sit unread in a mailbox; this
 * puts them in front of the user on whatever tab is open.
 *
 * Each new alert is shown, spoken once (the same speech the receptionists use;
 * not gated by Pause, because Pause is for conversation, not alarms), and
 * raised as a browser Notification when permitted. "Got it" POSTs
 * /api/receptionist-alerts/ack so it stops reappearing; a card whose alert the
 * server no longer lists (heard on a turn, or acked elsewhere) is removed.
 * A receptionist that is up but cannot read her alerts gets a card too.
 *
 * Same injected http/doc/setInterval shape as IntakeHaltAlert, so it's
 * unit-testable without a browser.
 *
 * Every failure card also carries a third button, "Execute agent" (preserving
 * "Got it" and "Show more" exactly as before): it builds a copy-paste
 * remediation prompt from the alert's own metadata
 * (abstract/remediation-prompt.js) and POSTs it once to
 * /api/alert-remediation/dispatch, which is idempotent per alert key on the
 * server side. The model selector next to it is read from
 * /api/remediation-models (monitoring/model_registry.py) so Claude Opus shows
 * disabled with the registry's own explanation rather than ever being offered
 * as a fake option.
 */

import { modelOptionState, pickProvider } from "../abstract/model-choice.js";
import { buildRemediationPrompt } from "../abstract/remediation-prompt.js";
import { mountRunSequence } from "../adw-run-sequence/adw-run-sequence.js";

// Keep the ADW embed behind the alert's injected seam.  The dashboard boot
// path uses this default; tests and other hosts can still supply a fake.
export function defaultMountRunSequence(host, options) {
  return mountRunSequence(host, options);
}

export class ReceptionistFailureAlert {
  constructor({
    http,
    doc = globalThis.document,
    speech = null,
    notify = defaultNotify(globalThis),
    storage = safeStorage(globalThis),
    intervalMs = 10000,
    setInterval: setIntervalFn = globalThis.setInterval?.bind(globalThis),
    setTimeout: setTimeoutFn = globalThis.setTimeout?.bind(globalThis),
    now = () => Date.now(),
    mountRunSequence = defaultMountRunSequence,
  } = {}) {
    if (!http)
      throw new Error("ReceptionistFailureAlert requires an HttpClient");
    this._http = http;
    this._doc = doc;
    this._speech = speech;
    this._notify = notify;
    this._storage = storage;
    this._intervalMs = intervalMs;
    this._setInterval = setIntervalFn;
    this._setTimeout = setTimeoutFn;
    this._now = now;
    this._mountRunSequence = mountRunSequence;
    this._cards = new Map(); // key -> element
    this._container = null;
    this._bar = null;
    this._barLabel = null;
    this._hidden = new Set(); // unackable keys hidden on this page
    this._early = new Set(); // keys whose card is about a task that has not ended
    this._modelOptionsPromise = null; // fetched once, shared by every card
  }

  start() {
    this.poll();
    if (this._setInterval)
      this._setInterval(() => this.poll(), this._intervalMs);
  }

  async poll() {
    let payload;
    try {
      payload = await this._http.getJSON("/api/receptionist-alerts");
    } catch {
      return; // the dashboard itself is down; nothing here can be shown
    }
    const live = new Map();
    for (const alert of payload?.alerts || []) {
      const key = alert.task_id
        ? `task:${alert.task_id}`
        : `${alert.agent}:${alert.id}`;
      const item = {
        agent: alert.agent,
        ids: [alert.id],
        title: alert.title || `${alert.name || alert.agent}: a task failed`,
        text:
          alert.diagnostics || alert.spoken || alert.error || "A task failed.",
        promptText: alert.prompt_text || "",
        name: alert.name || alert.agent,
        speech: alert.speech,
        severity: alert.severity || "notice",
        outcome: alert.outcome || "",
        actionable: alert.actionable !== false,
        needsOwner: alert.needs_owner || "",
        requestId: alert.request_id || "",
        early: EARLY_KINDS.has(alert.kind),
        // Where a watched task has got to (stuck at 2, 5, 10 minutes; failed; finished).
        stage: alert.stage || "",
      };
      const existing = live.get(key);
      if (existing) {
        existing.sources.push(item);
        existing.needsOwner ||= item.needsOwner;
        existing.stage ||= item.stage;
        existing.requestId ||= item.requestId;
        if (item.outcome !== "succeeded") existing.outcome = item.outcome;
        if (existing.early && !item.early) {
          existing.title = item.title;
          existing.text = item.text;
          existing.promptText = item.promptText;
          existing.speech = item.speech || existing.speech;
          existing.early = false;
        }
        if (severityRank(item.severity) > severityRank(existing.severity)) {
          existing.severity = item.severity;
          if (existing.early || !item.early) {
            // Once a task has failed, an older "it is stuck" no longer describes it, however severe.
            existing.title = item.title;
            existing.text = item.text;
            existing.promptText = item.promptText;
            existing.speech = item.speech || existing.speech;
            existing.actionable = item.actionable;
          }
        }
      } else {
        live.set(key, { ...item, sources: [item] });
      }
    }
    for (const err of payload?.errors || []) {
      live.set(`${err.agent}:unreadable`, {
        agent: err.agent,
        name: err.name || err.agent,
        ids: null,
        title: `${err.name || err.agent} can't read her failure alerts`,
        text: err.error || "unknown error",
        ackable: false,
        needsOwner: err.needs_owner || "",
        sources: [],
      });
    }
    for (const [key, el] of this._cards) {
      if (!live.has(key)) {
        this._removeCard(el);
        this._cards.delete(key);
      }
    }
    for (const key of this._hidden)
      if (!live.has(key)) this._hidden.delete(key);
    for (const key of this._early) if (!live.has(key)) this._early.delete(key);
    for (const [key, alert] of live) {
      if (this._early.has(key) && !alert.early) {
        // The task was stuck and has now failed: that is news, even about a card already seen or put away.
        this._removeCard(this._cards.get(key));
        this._cards.delete(key);
        this._hidden.delete(key);
        this._early.delete(key);
      }
      let shown = this._cards.get(key);
      if (shown && shown._alert.stage !== alert.stage) {
        // The same task has moved on: a new card, said again.
        this._removeCard(shown);
        this._cards.delete(key);
        shown = undefined;
      }
      if (shown && shown._alert.needsOwner !== alert.needsOwner) {
        // Who has to act has changed. Same alert, so it is redrawn and not said again.
        this._removeCard(shown);
        this._cards.set(key, this._card(key, alert));
      }
      if (this._cards.has(key) || this._hidden.has(key)) continue;
      if (alert.early) this._early.add(key);
      this._cards.set(key, this._card(key, alert));
      const heardAs = alert.stage ? `${key}:${alert.stage}` : key;
      if (this._firstHearing(alert.early ? `${key}:early` : heardAs))
        this._announce(alert);
    }
    this._syncBar();
  }

  async acknowledge(key, alert) {
    try {
      for (const source of alert.sources || [alert])
        await this._http.postJSON("/api/receptionist-alerts/ack", {
          agent: source.agent,
          ids: source.ids,
        });
    } catch {
      // Best-effort: hide it locally; if the ack never landed, the next poll
      // brings it back, which is the point.
    }
    this._removeCard(this._cards.get(key));
    this._cards.delete(key);
    this._syncBar();
  }

  /** Detaches a card and, if it ever mounted a live run-sequence diagram
   * (see `_showWatchLocation`), stops that diagram's own polling loop --
   * otherwise it would keep hitting `/api/adw-debugger/run` forever. */
  _removeCard(el) {
    el?._liveRun?.unmount();
    el?.remove();
  }

  /**
   * True the first time this browser meets an alert. Every page load used to
   * re-speak every unacknowledged alert, so a phone reload with four pending
   * read all four aloud again; the card still shows, the voice doesn't repeat.
   */
  _firstHearing(key) {
    if (!this._storage) return true;
    let heard = [];
    try {
      heard = JSON.parse(this._storage.getItem(HEARD_KEY) || "[]");
      if (!Array.isArray(heard)) heard = [];
    } catch {
      heard = [];
    }
    if (heard.includes(key)) return false;
    heard.push(key);
    try {
      this._storage.setItem(HEARD_KEY, JSON.stringify(heard.slice(-200)));
    } catch {
      // storage full or blocked: speaking twice beats never speaking
    }
    return true;
  }

  _announce(alert) {
    try {
      this._speech?.speak?.(alert.speech || plainSpeech(alert), alert.agent);
    } catch {
      // speech is a courtesy; the card is the record
    }
    try {
      this._notify?.(alert.title, alert.text);
    } catch {
      // ditto
    }
  }

  _box() {
    if (this._container && this._container.parent !== null)
      return this._container;
    const box = this._doc.createElement("div");
    box.id = "receptionist-failure-alerts";
    box.className = "receptionist-failure-alerts";
    // Phone-safe: never wider than the screen, never taller than it, and
    // scrollable inside itself, so every card's buttons can be reached even
    // when a dozen long alerts are stacked.
    Object.assign(box.style, {
      position: "fixed",
      top: "12px",
      right: "12px",
      zIndex: "10000",
      width: "min(420px, calc(100vw - 24px))",
      maxHeight: "calc(100vh - 24px)",
      overflowY: "auto",
      overscrollBehavior: "contain",
      WebkitOverflowScrolling: "touch",
      display: "flex",
      flexDirection: "column",
      gap: "8px",
    });
    // A later assignment the browser doesn't understand is ignored, so this
    // upgrades to the visible-viewport height where supported (mobile URL bar).
    box.style.maxHeight = "calc(100dvh - 24px)";
    this._doc.body.appendChild(box);
    this._container = box;
    return box;
  }

  /** "Dismiss all" bar, shown only while two or more cards are stacked. */
  _syncBar() {
    const box = this._box();
    const count = this._cards.size;
    if (count < 2) {
      this._bar?.remove();
      this._bar = null;
      return;
    }
    if (!this._bar) {
      const bar = this._doc.createElement("div");
      bar.className = "receptionist-failure-alerts-bar";
      Object.assign(bar.style, {
        position: "sticky",
        top: "0",
        zIndex: "1",
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        gap: "8px",
        background: "#2b2b2b",
        color: "#fff",
        padding: "6px 8px 6px 12px",
        borderRadius: "6px",
        fontSize: "14px",
        boxShadow: "0 2px 8px rgba(0,0,0,.4)",
      });
      const label = this._doc.createElement("span");
      label.className = "receptionist-failure-alerts-count";
      const all = this._doc.createElement("button");
      all.type = "button";
      all.className = "receptionist-failure-alerts-dismiss-all";
      all.textContent = "Dismiss all";
      Object.assign(all.style, buttonStyle());
      all.addEventListener("click", () => this.dismissAll());
      bar.appendChild(label);
      bar.appendChild(all);
      this._bar = bar;
      this._barLabel = label;
      box.insertBefore(bar, box.children[0] || null);
    }
    this._barLabel.textContent = `${count} alerts`;
  }

  /** Acknowledge (or locally hide) every card at once. */
  async dismissAll() {
    for (const [key, el] of [...this._cards]) {
      const alert = el._alert;
      if (alert?.ackable === false) this._hide(key);
      else await this.acknowledge(key, alert);
    }
    this._syncBar();
  }

  /**
   * A card with nothing to acknowledge (a receptionist that can't read her
   * alerts) is hidden on this page only; it returns if the condition clears
   * and recurs, but not on every poll while it persists.
   */
  _hide(key) {
    this._hidden.add(key);
    this._cards.get(key)?.remove();
    this._cards.delete(key);
    this._syncBar();
  }

  _card(key, alert) {
    const card = this._doc.createElement("div");
    card.className = "receptionist-failure-alert";
    card.dataset.alertKey = key;
    card._alert = alert;
    // Only a failure is red. A Bridge task that succeeded (a relay reply, a
    // scan filed) is news, not an alarm, so it gets a calm card of its own;
    // same for a source that explicitly marked itself not actionable yet
    // (e.g. the ADW supervisor's "warn" tier, which is "no action taken,
    // continue observing" by its own design -- not a failure to dispatch an
    // agent against).
    const tone =
      alert.outcome === "succeeded"
        ? TONES.done
        : alert.actionable === false
          ? TONES.notice
          : TONES.failed;
    card.dataset.tone = tone.name;
    Object.assign(card.style, {
      position: "relative",
      flex: "0 0 auto",
      background: tone.background,
      color: "#fff",
      padding: "10px 48px 10px 12px",
      borderRadius: "6px",
      boxShadow: "0 2px 8px rgba(0,0,0,.4)",
      fontSize: "14px",
      lineHeight: "1.35",
      overflowWrap: "anywhere",
    });
    const title = this._doc.createElement("strong");
    title.textContent = alert.title;
    const text = this._doc.createElement("div");
    text.className = "receptionist-failure-alert-text";
    text.textContent = alert.text;
    const long = String(alert.text || "").length > LONG_TEXT;
    if (long) Object.assign(text.style, CLAMPED);
    card.appendChild(title);
    card.appendChild(text);
    if (alert.ackable !== false) {
      const ack = this._doc.createElement("button");
      ack.type = "button";
      ack.className = "receptionist-failure-alert-ack";
      ack.textContent = "Got it";
      Object.assign(ack.style, buttonStyle(tone.background), {
        marginTop: "8px",
      });
      ack.addEventListener("click", () => this.acknowledge(key, alert));
      card.appendChild(ack);
    }
    // A failed repair or a network outage stays red, and says who has to act.
    if (tone.name === "failed")
      card.appendChild(
        alert.needsOwner
          ? this._ownerNote(alert.needsOwner)
          : this._executeBlock(key, alert, tone),
      );
    if (long) {
      const more = this._doc.createElement("button");
      more.type = "button";
      more.className = "receptionist-failure-alert-more";
      more.textContent = "Show more";
      Object.assign(more.style, buttonStyle(tone.background), {
        marginTop: "8px",
        marginLeft: "8px",
        background: "transparent",
        color: "#fff",
        border: "1px solid rgba(255,255,255,.7)",
      });
      let open = false;
      more.addEventListener("click", () => {
        open = !open;
        Object.assign(text.style, open ? UNCLAMPED : CLAMPED);
        more.textContent = open ? "Show less" : "Show more";
      });
      card.appendChild(more);
    }
    // The close button is pinned to the card's top-right corner, so it is
    // reachable without scrolling through a long message, and big enough to
    // hit with a thumb.
    const close = this._doc.createElement("button");
    close.type = "button";
    close.className = "receptionist-failure-alert-close";
    close.textContent = "\u00d7";
    close.setAttribute("aria-label", "Dismiss alert");
    Object.assign(close.style, {
      position: "absolute",
      top: "2px",
      right: "2px",
      width: "44px",
      height: "44px",
      border: "none",
      background: "transparent",
      color: "#fff",
      fontSize: "26px",
      lineHeight: "1",
      cursor: "pointer",
    });
    close.addEventListener("click", () =>
      alert.ackable === false ? this._hide(key) : this.acknowledge(key, alert),
    );
    card.appendChild(close);
    this._box().appendChild(card);
    return card;
  }

  /** In place of "Execute agent": why no coding agent is offered for this alert. */
  _ownerNote(reason) {
    const note = this._doc.createElement("div");
    note.className = "receptionist-failure-alert-owner";
    Object.assign(note.style, { marginTop: "8px", fontWeight: "600" });
    note.textContent = `Needs its owner. ${reason}`;
    return note;
  }

  /**
   * The "Execute agent" button, its model selector, a status line and a
   * read-only copy of the remediation prompt. Always exactly these three
   * primary buttons on a failure card: "Got it", "Show more" (when the text
   * is long enough to clamp) and this one; the model selector is secondary
   * chrome below them, not a fourth button.
   */
  _executeBlock(key, alert, tone) {
    const wrap = this._doc.createElement("div");
    wrap.className = "receptionist-failure-alert-execute-wrap";
    Object.assign(wrap.style, { marginTop: "8px" });

    const execute = this._doc.createElement("button");
    execute.type = "button";
    execute.className = "receptionist-failure-alert-execute";
    execute.textContent = "Execute agent";
    Object.assign(execute.style, buttonStyle(tone.background));
    wrap.appendChild(execute);

    const modelLabel = this._doc.createElement("label");
    modelLabel.className = "receptionist-failure-alert-model-label";
    Object.assign(modelLabel.style, {
      marginLeft: "8px",
      fontSize: "12px",
      verticalAlign: "middle",
    });
    modelLabel.textContent = "Model: ";
    const modelSelect = this._doc.createElement("select");
    modelSelect.className = "receptionist-failure-alert-model-select";
    const sonnetOption = this._doc.createElement("option");
    sonnetOption.value = "claude-sonnet";
    sonnetOption.textContent = "Claude Sonnet";
    const opusOption = this._doc.createElement("option");
    opusOption.value = "claude-opus";
    opusOption.textContent = "Claude Opus (checking availability…)";
    opusOption.disabled = true;
    modelSelect.appendChild(sonnetOption);
    modelSelect.appendChild(opusOption);
    modelSelect.value = "claude-sonnet"; // default, mirrored for the fake-DOM test double
    modelLabel.appendChild(modelSelect);
    wrap.appendChild(modelLabel);

    const status = this._doc.createElement("div");
    status.className = "receptionist-failure-alert-dispatch-status";
    Object.assign(status.style, { marginTop: "6px", fontSize: "12px" });
    wrap.appendChild(status);

    const promptBox = this._doc.createElement("textarea");
    promptBox.className = "receptionist-failure-alert-prompt";
    promptBox.readOnly = true;
    promptBox.setAttribute("aria-label", "Copy-paste remediation prompt");
    Object.assign(promptBox.style, {
      display: "block",
      width: "100%",
      marginTop: "6px",
      minHeight: "70px",
      fontFamily: "monospace",
      fontSize: "11px",
      color: "#222",
      boxSizing: "border-box",
    });
    promptBox.value = buildRemediationPrompt(alert);
    wrap.appendChild(promptBox);

    this._ensureModelOptions().then((payload) => {
      const provider = pickProvider(payload?.providers, "claude-opus");
      const { enabled, reason } = modelOptionState(provider);
      opusOption.disabled = !enabled;
      opusOption.textContent = enabled
        ? "Claude Opus"
        : `Claude Opus (unavailable: ${reason})`;
    });

    execute.addEventListener("click", () =>
      this._executeAgent(key, alert, {
        execute,
        status,
        modelSelect,
        promptBox,
      }),
    );
    return wrap;
  }

  /** Fetched once per instance and shared by every card's model selector. */
  _ensureModelOptions() {
    if (!this._modelOptionsPromise) {
      this._modelOptionsPromise = this._http
        .getJSON("/api/remediation-models")
        .catch(() => null);
    }
    return this._modelOptionsPromise;
  }

  /**
   * Submits exactly one idempotent remediation task for this alert key.
   * Disabling the button synchronously, before the POST even starts, is what
   * stops a duplicate click (or a second click while the first is still in
   * flight) from submitting twice; the server's own ledger
   * (remediation_dispatch.py) is the second, authoritative guard across tabs
   * and reloads. A failed or unsupported dispatch re-enables the button for a
   * retry and never claims the agent ran.
   */
  async _executeAgent(key, alert, els) {
    const { execute, status, modelSelect, promptBox } = els;
    if (execute.disabled) return;
    execute.disabled = true;
    status.textContent = "Submitting…";
    // Exactly the prompt the user is looking at in the box -- never a rebuilt one.
    const prompt = promptBox.value;
    let response;
    try {
      const url = "/api/alert-remediation/dispatch";
      const body = {
        alert_key: key,
        model_id: modelSelect.value,
        prompt,
        title: alert.title || "",
        agent: alert.agent || "",
        task_id: (alert.ids || [])[0] || "",
      };
      response = alert.requestId
        ? await this._http
            .postJSON(url, { ...body, request_id: alert.requestId })
            .catch((err) => {
              // A server rolled back to before request_id refuses the body, so nothing was sent.
              if (!/^HTTP 400\b[\s\S]*request_id/.test(err?.message || ""))
                throw err;
              return this._http.postJSON(url, body);
            })
        : await this._http.postJSON(url, body);
    } catch (err) {
      status.textContent = `Could not reach the dashboard to dispatch (${err?.message || err}). Copy the prompt below instead.`;
      execute.disabled = false;
      return;
    }
    if (response?.ok) {
      status.textContent = response.already_submitted
        ? `Already submitted — task ${response.task_id || "pending"} (${response.status || "submitted"}).`
        : `Submitted — task ${response.task_id || "pending"} (${response.status || "queued"}).`;
      // Stays disabled: one idempotent task per alert, not resubmitted.
      this._watchRemediation(
        key,
        status,
        response.task_id,
        this._now(),
        execute,
      );
    } else if (response?.needs_owner) {
      status.textContent = `Needs its owner. ${response.detail || response.error}`; // stays disabled
    } else {
      status.textContent = `Not executed: ${response?.detail || response?.error || "the agent could not be dispatched"}. Copy the prompt below instead.`;
      execute.disabled = false;
    }
  }

  /**
   * Follows the dispatched task through /api/alert-remediation/status until it
   * finishes, the card goes away, or WATCH_LIMIT_MS passes -- bounded, never
   * an indefinite poll. The Bridge token stays on the server; this only ever
   * names the alert key.
   */
  _watchRemediation(key, status, taskId, startedAt, execute) {
    if (!this._setTimeout) return;
    const elapsed = this._now() - startedAt;
    if (elapsed >= WATCH_LIMIT_MS) {
      status.textContent = `Task ${taskId} is still running on the Bridge after ${minutes(elapsed)}; stopped watching here — see Worker Activity for its result.`;
      return;
    }
    const delay = elapsed < 60000 ? WATCH_FAST_MS : WATCH_SLOW_MS;
    this._setTimeout(async () => {
      if (!this._cards.has(key)) return; // card dismissed: stop watching
      let live;
      try {
        live = await this._http.getJSON(
          `/api/alert-remediation/status?alert_key=${encodeURIComponent(key)}`,
        );
      } catch (err) {
        live = { ok: false, detail: err?.message || String(err) };
      }
      const since = minutes(this._now() - startedAt);
      if (live?.ok && live.terminal) {
        // a task that died may be tried again, until the server says its owner must act
        execute.disabled = live.succeeded === true || Boolean(live.needs_owner);
        status.textContent = live.succeeded
          ? `Completed — task ${taskId} succeeded after ${since}.${live.summary ? ` ${live.summary}` : ""}`
          : `Agent task ${taskId} ended ${live.state}${live.detail ? `: ${live.detail}` : ""}.${live.needs_owner ? ` Needs its owner. ${live.needs_owner}` : ""}`;
        return;
      }
      if (live?.ok) {
        status.textContent = `Task ${taskId}: ${live.state} (${since}).`;
      } else if (
        live?.error === "status_unsupported" ||
        live?.error === "not_submitted"
      ) {
        status.textContent = `Submitted — task ${taskId}; progress isn't available from this host (${live.detail}).`;
        return;
      } else {
        status.textContent = `Task ${taskId}: status unavailable (${live?.detail || live?.error || "no answer"}); retrying.`;
      }
      this._watchRemediation(key, status, taskId, startedAt, execute);
    }, delay);
  }
}

/** Progress polling: every 5s for the first minute, then every 15s, for at most 45 minutes. */
const WATCH_FAST_MS = 5000;
const WATCH_SLOW_MS = 15000;
const WATCH_LIMIT_MS = 45 * 60 * 1000;

function minutes(ms) {
  const s = Math.max(0, Math.round(ms / 1000));
  return s < 60 ? `${s}s` : `${Math.floor(s / 60)}m ${s % 60}s`;
}

/** Trouble with a task that has not ended. Its later failure is a separate thing to say. */
const EARLY_KINDS = new Set([
  "task_queued_too_long",
  "task_running_too_long",
  "task_worker_lost",
  "task_retried",
  // the ADW supervisor's own steps before a task has ended
  "task_warn",
  "task_recommend",
  "task_diagnose",
  "task_incident",
  "task_unreadable",
]);

/** For an alert that brings no speech of its own. Its title and text may quote an error or somebody's
 * private words, and speech goes to an online voice service, so they are shown and never spoken. */
function plainSpeech(alert) {
  const name = /^[A-Za-z][\w .'-]{0,39}$/.test(alert.name || "")
    ? alert.name
    : "The dashboard";
  return alert.outcome === "succeeded"
    ? `${name} finished a task.`
    : `${name} has an alert. See the dashboard.`;
}
const HEARD_KEY = "receptionist-failure-alerts:heard";
const LONG_TEXT = 180;
const CLAMPED = {
  display: "-webkit-box",
  WebkitLineClamp: "4",
  WebkitBoxOrient: "vertical",
  overflow: "hidden",
};
const UNCLAMPED = {
  display: "block",
  WebkitLineClamp: "unset",
  WebkitBoxOrient: "unset",
  overflow: "visible",
};

const TONES = {
  failed: { name: "failed", background: "#b00020" },
  done: { name: "done", background: "#1e5a3c" },
  notice: { name: "notice", background: "#394b59" },
};

function buttonStyle(color = "#b00020") {
  return {
    minHeight: "36px",
    padding: "6px 14px",
    border: "none",
    borderRadius: "4px",
    background: "#fff",
    color,
    fontWeight: "600",
    fontSize: "14px",
    cursor: "pointer",
  };
}

function severityRank(severity) {
  return { notice: 1, escalated: 2, urgent: 3 }[severity] || 0;
}

/** A browser Notification when the user has allowed them; asks once if not. */
function defaultNotify(win) {
  const N = win?.Notification;
  if (!N) return null;
  return (title, body) => {
    if (N.permission === "granted")
      new N(title, { body, requireInteraction: true });
    else if (N.permission === "default") N.requestPermission?.();
  };
}

/** localStorage, or null where it is missing or throws (private windows). */
function safeStorage(win) {
  try {
    const store = win?.localStorage;
    if (!store) return null;
    store.getItem(HEARD_KEY);
    return store;
  } catch {
    return null;
  }
}
