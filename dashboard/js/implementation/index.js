/**
 * implementation/ barrel — concrete subclasses that bind each abstract
 * interface in ../abstract/ to a real browser API. Import these from
 * dashboard.html (or a bundler entry) to replace the inline AM/SM logic.
 */

export {
  AgentVoiceCatalog,
  DEFAULT_AGENT_VOICE_PREFERENCES,
  FEMALE_VOICE_RE,
  MALE_VOICE_RE,
} from "../abstract/agent-voice-catalog.interface.js";
export {
  AgentEventKind,
  agentEvent,
  ConversationAgent,
  isSpeakable,
  parseAgentEvent,
  SPEAKABLE_KINDS,
  TurnCancelledError,
} from "../abstract/conversation-agent.interface.js";
export {
  parseCompletenessDecision,
  parseNoteCommandOutcome,
} from "../abstract/note-command-contracts.js";
export { NoteDocument } from "../abstract/note-document.interface.js";
export { ReceptionistTranscriptController } from "../abstract/receptionist-transcript-controller.js";
export {
  Clock,
  IdSource,
  ManualClock,
  SequentialIdSource,
} from "../abstract/session-clock.js";
export {
  RejectionReason,
  SpokenOutputPolicy,
} from "../abstract/spoken-output-policy.js";
export { TranscriptBuffer } from "../abstract/transcript-buffer.js";
export { VoiceCommandChannel } from "../abstract/voice-command-channel.js";
export {
  IllegalTransitionError,
  SessionState,
  VoiceSession,
} from "../abstract/voice-session.js";
export { ActivePoller } from "./active-poller.js";
export { AdwPromptDialog } from "./adw-prompt-dialog.js";
export { AgentActivityPoller } from "./agent-activity-poller.js";
export {
  AgentAssignmentsController,
  buildClaudeSdkAccountSelect,
  buildOauthAccountSelect,
} from "./agent-assignments-panel.js";
export { AgentHealthPoller } from "./agent-health-poller.js";
export { AgentStreamController } from "./agent-stream-controller.js";
export {
  AgentWindowHandoff,
  BrowserAgentWindows,
  CASHY_AGENT_ID,
  FRONT_DESK_WINDOW,
  LIZ_AGENT_ID,
  MAZDA_AGENT_ID,
  SYDNEY_AGENT_ID,
  wakePhraseIntentPolicy,
  YOLANDA_AGENT_ID,
} from "./agent-window-handoff.js";
export { AgentsRouterRenderer } from "./agents-router-renderer.js";
export { BrowserSpeechRecognitionListener } from "./browser-speech-recognition-listener.js";
export { BrowserSpeechSynthesizer } from "./browser-speech-synthesizer.js";
export { DomChatGptProviderAccountController } from "./chatgpt-provider-account-panel.js";
export { ClaudeSdkActivityController } from "./claude-sdk-activity-controller.js";
export { ClaudeSdkTokenRateController } from "./claude-sdk-token-rate-controller.js";
export { CodeChangeAlert } from "./code-change-alert.js";
export { DomCodexSyncController } from "./codex-sync-panel.js";
export { CodexWatchdogController } from "./codex-watchdog-controller.js";
export {
  ConnectionLogController,
  ConnectionTestController,
  classifyConnectionStatus,
} from "./connection-controllers.js";
export { buildConversationContextRow } from "./conversation-context-panel.js";
export { DashboardStatementReviewActions } from "./dashboard-statement-review-actions.js";
export {
  AgentCardRenderer,
  buildModelRow,
  ChatDetailRenderer,
  InputOptionsRenderer,
  renderReplyRows,
  StreamDetailRenderer,
} from "./detail-renderers.js";
export {
  buildProcessDocumentRequest,
  buildProcessPdfRequest,
  DocumentPipelineController,
  describePipelineStage,
  summarizeParsed,
} from "./document-pipeline-controller.js";
export { DomConsoleView } from "./dom-console-view.js";
export { DomDocumentPipelineView } from "./dom-document-pipeline-view.js";
export { DomNavLiveSync } from "./dom-nav-live-sync.js";
export { DomNavigationController } from "./dom-navigation-controller.js";
export { DomTabFactory } from "./dom-tab-factory.js";
export { DomVendorReviewView } from "./dom-vendor-review-view.js";
export { EdgeTtsSpeechSynthesizer } from "./edge-tts-speech-synthesizer.js";
export { EgCategoryPicker } from "./eg-category-picker.js";
export { EgFinanceController } from "./eg-finance-controller.js";
export { FakeConversationAgent } from "./fake-conversation-agent.js";
export { FetchHttpClient } from "./fetch-http-client.js";
export {
  HttpCompletenessDetector,
  HttpNoteCommandInterpreter,
} from "./http-note-command-services.js";
export { IntakeHaltAlert } from "./intake-halt-alert.js";
export {
  CompositeLatencySink,
  ConsoleLatencySink,
  HttpLatencySink,
  PerformanceClock,
} from "./latency-telemetry.js";
export {
  LETTA_TURN_TIMEOUT_MS,
  LettaAgentAdapter,
} from "./letta-agent-adapter.js";
export { MediaRecorderVoiceRecorder } from "./media-recorder-voice-recorder.js";
export { ModelStatsHealthMonitor } from "./model-stats-health-monitor.js";
export { NoteCommandPanelRenderer } from "./note-command-panel.js";
export { PausableAudioGate } from "./pausable-audio-gate.js";
export {
  buildPrinterRepairRequest,
  PrinterRepairController,
} from "./printer-repair-controller.js";
export { ReceptionistFailureAlert } from "./receptionist-failure-alert.js";
export { RolFinanceReportsController } from "./rol-finance-reports-controller.js";
export { ScannerDiagnosticsController } from "./scanner-diagnostics-controller.js";
export { SequentialSpeechQueue } from "./sequential-speech-queue.js";
export {
  buildServerActionRequest,
  ServerActionController,
} from "./server-action-controller.js";
export { ServerHealthMonitor } from "./server-health-monitor.js";
export {
  classifyServerStatus,
  ServerLogController,
} from "./server-log-controller.js";
export { StatementReviewDialog } from "./statement-review-dialog.js";
export { StreamingLettaAgentAdapter } from "./streaming-letta-agent-adapter.js";
export {
  RandomIdSource,
  SystemClock,
} from "./system-session-primitives.js";
export { TestChatAgentAdapter } from "./test-chat-agent-adapter.js";
export {
  EditableDarkNoteSurface,
  EditableTextareaSurface,
  ReadOnlyNoteSurface,
} from "./textarea-note-surfaces.js";
export { TranscriptSyncedNote } from "./transcript-synced-note.js";
export { VendorReviewController } from "./vendor-review-controller.js";
export { VisionHaltAlert } from "./vision-halt-alert.js";
export {
  loadXterm,
  mountTerminal,
  XtermTerminalLauncher,
} from "./xterm-terminal-launcher.js";
