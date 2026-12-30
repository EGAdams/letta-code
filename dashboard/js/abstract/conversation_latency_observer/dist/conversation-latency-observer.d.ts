export declare const LatencyMilestone: Readonly<{
  readonly SPEECH_ENDED: "speech_ended";
  readonly TRANSCRIPT_READY: "transcript_ready";
  readonly AGENT_REQUESTED: "agent_requested";
  readonly FIRST_AGENT_DELTA: "first_agent_delta";
  readonly FIRST_SENTENCE_QUEUED: "first_sentence_queued";
  readonly FIRST_TTS_REQUESTED: "first_tts_requested";
  readonly FIRST_AUDIO_READY: "first_audio_ready";
  readonly FIRST_AUDIO_PLAYING: "first_audio_playing";
}>;
export type LatencyMilestoneValue =
  (typeof LatencyMilestone)[keyof typeof LatencyMilestone];
export declare const LatencyOutcome: Readonly<{
  readonly COMPLETED: "completed";
  readonly INTERRUPTED: "interrupted";
  readonly FAILED: "failed";
}>;
export type LatencyOutcomeValue =
  (typeof LatencyOutcome)[keyof typeof LatencyOutcome];
export type ConversationInputMode = "push_to_talk" | "continuous" | "typed";
export interface LatencyTraceContext {
  sessionId: string;
  generationId: string;
  agentId: string;
  inputMode: ConversationInputMode;
}
export interface LatencyMilestoneDetail {
  sequence?: number;
  transport?: string;
}
export interface LatencySample {
  atMs: number;
  detail?: Readonly<LatencyMilestoneDetail>;
}
export interface LatencyDurations {
  speechToTranscript?: number;
  agentToFirstDelta?: number;
  firstDeltaToSentence?: number;
  ttsToAudioReady?: number;
  audioReadyToPlayback?: number;
  agentToFirstAudio?: number;
  speechToFirstAudio?: number;
}
export interface LatencyReport {
  readonly traceId: string;
  readonly context: Readonly<LatencyTraceContext>;
  readonly outcome: LatencyOutcomeValue;
  readonly startedAtMs: number;
  readonly finishedAtMs: number;
  readonly samples: Readonly<
    Partial<Record<LatencyMilestoneValue, Readonly<LatencySample>>>
  >;
  readonly durationsMs: Readonly<LatencyDurations>;
}
export interface MonotonicClockPort {
  now(): number;
}
export interface TraceIdSourcePort {
  next(): string;
}
export interface LatencyReportSinkPort {
  publish(report: LatencyReport): void;
}
export interface ConversationLatencyObserverPort {
  begin(context: LatencyTraceContext): string;
  mark(
    traceId: string,
    milestone: LatencyMilestoneValue,
    detail?: LatencyMilestoneDetail,
  ): boolean;
  finish(traceId: string, outcome: LatencyOutcomeValue): LatencyReport | null;
  discard(traceId: string, reason: string): boolean;
}
export interface ConversationLatencyObserverDependencies {
  clock: MonotonicClockPort;
  traceIds: TraceIdSourcePort;
  sink: LatencyReportSinkPort;
}
/** Observer for latency telemetry. It never controls conversation behavior. */
export declare class ConversationLatencyObserver
  implements ConversationLatencyObserverPort
{
  private readonly clock;
  private readonly traceIds;
  private readonly sink;
  private readonly active;
  private readonly issued;
  constructor({
    clock,
    traceIds,
    sink,
  }: ConversationLatencyObserverDependencies);
  begin(context: LatencyTraceContext): string;
  mark(
    traceId: string,
    milestone: LatencyMilestoneValue,
    detail?: LatencyMilestoneDetail,
  ): boolean;
  finish(traceId: string, outcome: LatencyOutcomeValue): LatencyReport | null;
  discard(traceId: string, _reason: string): boolean;
}
