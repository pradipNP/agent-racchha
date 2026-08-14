/** Explicit state machine for always-on voice listening. */

export type ListenerState =
  | "IDLE"
  | "LISTENING_FOR_WAKE"
  | "CAPTURING_COMMAND"
  | "PROCESSING_COMMAND"
  | "EXECUTING_TASK"
  | "SPEAKING"
  | "ERROR"
  | "STOPPED";

export type ListenerEvent =
  | { type: "ENABLE" }
  | { type: "DISABLE" }
  | { type: "STOP" }
  | { type: "WAKE_DETECTED" }
  | { type: "COMMAND_CAPTURED" }
  | { type: "PROCESSING_STARTED" }
  | { type: "EXECUTION_STARTED" }
  | { type: "SPEAKING_STARTED" }
  | { type: "CYCLE_COMPLETE" }
  | { type: "ERROR" }
  | { type: "RECOVER" };

const TRANSITIONS: Record<ListenerState, Partial<Record<ListenerEvent["type"], ListenerState>>> = {
  IDLE: {
    ENABLE: "LISTENING_FOR_WAKE",
    STOP: "STOPPED",
  },
  LISTENING_FOR_WAKE: {
    DISABLE: "IDLE",
    STOP: "STOPPED",
    WAKE_DETECTED: "CAPTURING_COMMAND",
    PROCESSING_STARTED: "PROCESSING_COMMAND",
    ERROR: "ERROR",
  },
  CAPTURING_COMMAND: {
    DISABLE: "IDLE",
    STOP: "STOPPED",
    COMMAND_CAPTURED: "PROCESSING_COMMAND",
    PROCESSING_STARTED: "PROCESSING_COMMAND",
    ERROR: "ERROR",
  },
  PROCESSING_COMMAND: {
    DISABLE: "IDLE",
    STOP: "STOPPED",
    EXECUTION_STARTED: "EXECUTING_TASK",
    ERROR: "ERROR",
  },
  EXECUTING_TASK: {
    DISABLE: "IDLE",
    STOP: "STOPPED",
    SPEAKING_STARTED: "SPEAKING",
    CYCLE_COMPLETE: "LISTENING_FOR_WAKE",
    ERROR: "ERROR",
  },
  SPEAKING: {
    DISABLE: "IDLE",
    STOP: "STOPPED",
    CYCLE_COMPLETE: "LISTENING_FOR_WAKE",
    ERROR: "ERROR",
  },
  ERROR: {
    DISABLE: "IDLE",
    STOP: "STOPPED",
    RECOVER: "LISTENING_FOR_WAKE",
  },
  STOPPED: {
    ENABLE: "LISTENING_FOR_WAKE",
  },
};

export function transitionListenerState(
  current: ListenerState,
  event: ListenerEvent,
): ListenerState {
  const next = TRANSITIONS[current]?.[event.type];
  if (!next) {
    return current;
  }
  return next;
}

/** Wake detection is only allowed in this state. */
export function shouldDetectWake(state: ListenerState): boolean {
  return state === "LISTENING_FOR_WAKE";
}

/** Microphone wake probing must pause during task execution and TTS cooldown. */
export function isWakeListeningSuspended(state: ListenerState): boolean {
  return (
    state === "CAPTURING_COMMAND" ||
    state === "PROCESSING_COMMAND" ||
    state === "EXECUTING_TASK" ||
    state === "SPEAKING"
  );
}

/** Returns true when always-listening loop should be active. */
export function isAlwaysListeningActive(state: ListenerState): boolean {
  return state !== "IDLE" && state !== "STOPPED";
}
