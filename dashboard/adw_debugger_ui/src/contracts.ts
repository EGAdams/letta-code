// Every interface the debugger is built from. Implementations depend on these,
// never on each other; src/main.ts is the only file that names a concrete class.

export type PhaseStatus = "waiting" | "running" | "stalled" | "fail" | "pass";
export type RunStatus = "running" | "success" | "fail" | "interrupted";

/** One recorded event, as GET /api/adw-debugger/feed delivers it. */
export interface DebugEvent {
  cursor: number;
  event_id: string;
  recorded_at: string;
  kind: string;
  message: string;
  machine: string;
  execution_host?: string | null;
  adw_name: string;
  run_id: string;
  phase_id: string;
  phase_name: string;
  instance_id: string;
  attempt: number | null;
  status: "running" | "pass" | "fail" | null;
  source_instance: string;
  target_instance: string;
  tool: string;
  call_id: string;
  deadline_at: string | null;
  payload?: Record<string, unknown>;
}

export interface RunFailure {
  detail: string;
  recorded_at: string;
  agent: string;
}

export interface DebugRun {
  failure?: RunFailure;
  run_id: string;
  adw_name: string;
  status: RunStatus;
  started_at: string;
  ended_at: string | null;
  process_alive: boolean | null;
  execution_host?: string | null;
}

export interface FeedPage {
  ok: boolean;
  error: string;
  machine: string;
  server_now: string;
  stall_timeout_seconds: number;
  adw_names: string[];
  bootstrap: boolean;
  cursor: number;
  runs: DebugRun[];
  events: DebugEvent[];
}

export type ConnectionState =
  | { status: "connecting" }
  | { status: "connected" }
  | { status: "disconnected"; reason: string; attempts: number }
  | { status: "degraded"; reason: string };

export interface FeedListener {
  onPage(page: FeedPage): void;
  onConnection(state: ConnectionState): void;
}

/** Observer subject: catch-up first, then live pages, resumable by cursor. */
export interface IAdwEventSource {
  subscribe(listener: FeedListener): () => void;
  start(): void;
  stop(): void;
  /** Ask now instead of at the next scheduled time (the view just came into sight). */
  wake(): void;
}

export interface IHttpJson {
  getJSON(url: string): Promise<unknown>;
}

export interface ITimer {
  set(callback: () => void, ms: number): unknown;
  clear(handle: unknown): void;
}

/** Milliseconds since the epoch, on the server's clock. */
export interface IClock {
  now(): number;
}

export interface StallVerdict {
  reason: string;
}

export interface StallInput {
  started: boolean;
  terminal: boolean;
  lastProgressAt: number;
  waitDeadlineAt: number | null;
  waitReason: string;
}

/** Strategy: has this phase gone quiet for too long? Null means no. */
export interface IStallPolicy {
  evaluate(
    phase: StallInput,
    nowMs: number,
    timeoutMs: number,
  ): StallVerdict | null;
}

export interface RunSummary {
  runId: string;
  status: RunStatus;
  startedAt: string;
}

export interface RunSelection {
  runId: string | null;
  pinReleased: boolean;
}

export type RunMode = "idle" | "live" | "completed" | "pinned";

/** Strategy: which run the view follows, and when it lets go of one. */
export interface IRunSelectionPolicy {
  select(current: RunSelection, runs: RunSummary[]): RunSelection;
  followLive(current: RunSelection, runs: RunSummary[]): RunSelection;
  mode(selection: RunSelection, runs: RunSummary[]): RunMode;
}

/** Per-run "cleared through this cursor" marks. Display state only. */
export interface IClearStore {
  get(runId: string): number;
  set(runId: string, cursor: number): void;
}

/** The dashboard's own terminal stream, which this feature never rewrites. */
export interface ILegacyTerminal {
  setVisible(visible: boolean): void;
}

/**
 * One participant. `runner` is the ADW itself, which starts every phase and
 * receives its outcome; `phase` is one phase instance.
 */
export interface DiagramColumn {
  instanceId: string;
  kind?: "runner" | "phase";
  name: string;
  attempt: number | null;
  status: PhaseStatus;
  statusLabel: string;
  detail: string;
  purpose: string;
  selected: boolean;
  /** Row index where this participant's activation bar starts; null = never active. */
  activeFrom?: number | null;
  /** Row index where it ends; null while still open (the bar runs to the last row). */
  activeTo?: number | null;
}

export interface DiagramRow {
  id: string;
  from: number;
  to: number;
  text: string;
  dashed: boolean;
  kind: string;
  failed?: boolean;
  /** Time since the run started, for the left-hand axis ("+120 ms"). */
  elapsed?: string;
}

export interface DiagramModel {
  runId: string;
  columns: DiagramColumn[];
  rows: DiagramRow[];
}

export interface RenderResult {
  model: DiagramModel;
  error: string;
}

/** Turns a diagram model into something safe to draw; keeps the last good one. */
export interface ISequenceDiagramRenderer {
  render(model: DiagramModel): RenderResult;
}

/**
 * One supervisor or agent record, as GET /api/live-activity delivers it. Empty
 * means the source did not record it; the debugger never fills a field in.
 */
export interface SupervisorEvent {
  at: string;
  machine: string;
  agent: string;
  kind: string;
  state: string;
  message: string;
  task_id: string;
  bridge_task_id: string;
  request_id: string;
  adw_id: string;
  source: string;
}

export interface SupervisorPage {
  ok: boolean;
  error: string;
  machine: string;
  server_now: string;
  supervisor_events: SupervisorEvent[];
  /** Agent task records from the same read; only the stalled ones are shown with the supervisors'. */
  agent_events?: SupervisorEvent[];
  gaps: string[];
}

export interface SupervisorListener {
  onPage(page: SupervisorPage): void;
  onConnection(state: ConnectionState): void;
}

/**
 * Observer subject over one machine's supervisor records. Read-only: nothing
 * here can write, clear or resend. `setMachine("")` is the machine serving the
 * dashboard.
 */
export interface ISupervisorEventSource {
  subscribe(listener: SupervisorListener): () => void;
  start(): void;
  stop(): void;
  wake(): void;
  setMachine(machine: string): void;
}
