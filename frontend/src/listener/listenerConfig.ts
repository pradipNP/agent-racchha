/** Configuration for always-on voice listening (Phase 4). */

/** Default wake activation phrases (matched after normalization). */
export const DEFAULT_WAKE_PHRASES = [
  "racchha gurubhai",
  "rachha gurubhai",
  "raccha gurubhai",
  "racchha",
] as const;

/** Short audio chunk used to probe for wake phrase after local VAD fires (ms). */
export const WAKE_PROBE_DURATION_MS = 2500;

/** Maximum time to wait for a command after wake-only activation (ms). */
export const COMMAND_CAPTURE_TIMEOUT_MS = 8000;

/** Silence duration that ends command capture (ms). */
export const COMMAND_SILENCE_DURATION_MS = 1500;

/** Cooldown after command/TTS completes before resuming wake listening (ms). */
export const POST_TTS_COOLDOWN_MS = 750;

/** Minimum gap between wake detections to prevent duplicate activation (ms). */
export const WAKE_DEBOUNCE_MS = 2000;

/** Local VAD speech threshold (0–1 RMS). */
export const VAD_SPEECH_THRESHOLD = 0.018;

/** How often VAD polls audio levels (ms). */
export const VAD_CHECK_INTERVAL_MS = 100;

/** UI-friendly labels for listener states. */
export const LISTENER_STATE_LABELS: Record<string, string> = {
  IDLE: "Off",
  LISTENING_FOR_WAKE: "Ready — say Racchha Gurubhai",
  CAPTURING_COMMAND: "Listening for command...",
  PROCESSING_COMMAND: "Processing...",
  EXECUTING_TASK: "Executing...",
  SPEAKING: "Speaking...",
  ERROR: "Microphone error",
  STOPPED: "Stopped",
};
