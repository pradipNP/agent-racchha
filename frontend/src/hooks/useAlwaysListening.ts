import { useCallback, useEffect, useReducer, useRef, useState } from "react";

import { recordFixedDuration, recordUntilSilenceOrTimeout } from "@/audio/audioRecorder";
import {
  acquireMicrophoneStream,
  releaseMicrophoneStream,
  sleep,
} from "@/audio/microphone";
import { createVoiceActivityMonitor } from "@/audio/voiceActivity";
import { executeCommand, transcribeAudio } from "@/api/backendClient";
import { CommandSessionGuard } from "@/listener/commandSession";
import {
  COMMAND_CAPTURE_TIMEOUT_MS,
  COMMAND_SILENCE_DURATION_MS,
  POST_TTS_COOLDOWN_MS,
  WAKE_DEBOUNCE_MS,
  WAKE_PROBE_DURATION_MS,
} from "@/listener/listenerConfig";
import {
  isWakeListeningSuspended,
  ListenerEvent,
  ListenerState,
  shouldDetectWake,
  transitionListenerState,
} from "@/listener/listenerState";
import { parseWakeTranscript } from "@/listener/wakePhrase";
import type { CommandResponse } from "@/types/backend";

export interface AlwaysListeningCallbacks {
  onRecognizedText?: (text: string) => void;
  onCommandResult?: (result: CommandResponse) => void;
  onError?: (message: string) => void;
}

interface UseAlwaysListeningResult {
  enabled: boolean;
  state: ListenerState;
  error: string | null;
  setEnabled: (value: boolean) => void;
}

function listenerReducer(state: ListenerState, event: ListenerEvent): ListenerState {
  return transitionListenerState(state, event);
}

export function useAlwaysListening(
  callbacks: AlwaysListeningCallbacks = {},
): UseAlwaysListeningResult {
  const [enabled, setEnabledState] = useState(false);
  const [state, dispatch] = useReducer(listenerReducer, "IDLE");
  const [error, setError] = useState<string | null>(null);

  const callbacksRef = useRef(callbacks);
  callbacksRef.current = callbacks;

  const streamRef = useRef<MediaStream | null>(null);
  const vadRef = useRef<ReturnType<typeof createVoiceActivityMonitor> | null>(null);
  const loopAbortRef = useRef<AbortController | null>(null);
  const sessionGuardRef = useRef(new CommandSessionGuard());
  const enabledRef = useRef(enabled);
  const stateRef = useRef(state);

  enabledRef.current = enabled;
  stateRef.current = state;

  const cleanupResources = useCallback(() => {
    loopAbortRef.current?.abort();
    loopAbortRef.current = null;
    vadRef.current?.dispose();
    vadRef.current = null;
    releaseMicrophoneStream(streamRef.current);
    streamRef.current = null;
  }, []);

  const dispatchSafe = useCallback((event: ListenerEvent) => {
    dispatch(event);
  }, []);

  const processCommand = useCallback(
    async (commandText: string, sessionId: string, signal: AbortSignal) => {
      if (!sessionGuardRef.current.isActive(sessionId)) {
        return;
      }

      const trimmed = commandText.trim();
      if (!trimmed) {
        sessionGuardRef.current.end(sessionId);
        dispatchSafe({ type: "RECOVER" });
        return;
      }

      dispatchSafe({ type: "PROCESSING_STARTED" });
      callbacksRef.current.onRecognizedText?.(trimmed);

      try {
        dispatchSafe({ type: "EXECUTION_STARTED" });
        const result = await executeCommand(trimmed);
        callbacksRef.current.onCommandResult?.(result);

        dispatchSafe({ type: "SPEAKING_STARTED" });
        await sleep(POST_TTS_COOLDOWN_MS, signal);
        dispatchSafe({ type: "CYCLE_COMPLETE" });
      } catch (err) {
        const message =
          err instanceof Error ? err.message : "Always-listening command failed.";
        callbacksRef.current.onError?.(message);
        setError(message);
        dispatchSafe({ type: "ERROR" });
        await sleep(POST_TTS_COOLDOWN_MS, signal).catch(() => undefined);
        dispatchSafe({ type: "RECOVER" });
      } finally {
        sessionGuardRef.current.end(sessionId);
      }
    },
    [dispatchSafe],
  );

  const captureCommandAfterWake = useCallback(
    async (signal: AbortSignal) => {
      const stream = streamRef.current;
      const vad = vadRef.current;
      if (!stream || !vad) {
        return;
      }

      dispatchSafe({ type: "WAKE_DETECTED" });

      try {
        const blob = await recordUntilSilenceOrTimeout({
          stream,
          maxDurationMs: COMMAND_CAPTURE_TIMEOUT_MS,
          waitForSilence: (innerSignal) =>
            vad.waitForSilence(COMMAND_SILENCE_DURATION_MS, innerSignal),
          signal,
        });

        if (blob.size === 0) {
          dispatchSafe({ type: "RECOVER" });
          return;
        }

        dispatchSafe({ type: "COMMAND_CAPTURED" });
        const transcription = await transcribeAudio(blob);
        const sessionId = sessionGuardRef.current.begin();
        if (!sessionId) {
          dispatchSafe({ type: "RECOVER" });
          return;
        }

        await processCommand(transcription.text, sessionId, signal);
      } catch (err) {
        if (err instanceof DOMException && err.name === "AbortError") {
          return;
        }
        const message =
          err instanceof Error ? err.message : "Command capture failed.";
        callbacksRef.current.onError?.(message);
        setError(message);
        dispatchSafe({ type: "ERROR" });
        dispatchSafe({ type: "RECOVER" });
      }
    },
    [dispatchSafe, processCommand],
  );

  const wakeLoop = useCallback(
    async (signal: AbortSignal) => {
      while (enabledRef.current && !signal.aborted) {
        const stream = streamRef.current;
        const vad = vadRef.current;
        if (!stream || !vad) {
          break;
        }

        if (!shouldDetectWake(stateRef.current) || isWakeListeningSuspended(stateRef.current)) {
          await sleep(150, signal);
          continue;
        }

        try {
          await vad.waitForSpeech(signal);
        } catch (err) {
          if (err instanceof DOMException && err.name === "AbortError") {
            return;
          }
          throw err;
        }

        if (!shouldDetectWake(stateRef.current) || signal.aborted) {
          continue;
        }

        if (!sessionGuardRef.current.shouldAcceptWake(Date.now(), WAKE_DEBOUNCE_MS)) {
          continue;
        }

        try {
          const probeBlob = await recordFixedDuration(
            stream,
            WAKE_PROBE_DURATION_MS,
            signal,
          );
          if (probeBlob.size === 0) {
            continue;
          }

          const transcription = await transcribeAudio(probeBlob);
          const parsed = parseWakeTranscript(transcription.text);
          if (!parsed.wakeDetected) {
            continue;
          }

          if (parsed.commandText) {
            const sessionId = sessionGuardRef.current.begin();
            if (!sessionId) {
              continue;
            }
            dispatchSafe({ type: "PROCESSING_STARTED" });
            callbacksRef.current.onRecognizedText?.(parsed.commandText);
            await processCommand(parsed.commandText, sessionId, signal);
            continue;
          }

          await captureCommandAfterWake(signal);
        } catch (err) {
          if (err instanceof DOMException && err.name === "AbortError") {
            return;
          }
          const message =
            err instanceof Error ? err.message : "Wake listening failed.";
          callbacksRef.current.onError?.(message);
          setError(message);
          dispatchSafe({ type: "ERROR" });
          await sleep(1000, signal).catch(() => undefined);
          dispatchSafe({ type: "RECOVER" });
        }
      }
    },
    [captureCommandAfterWake, dispatchSafe, processCommand],
  );

  const startListening = useCallback(async () => {
    setError(null);
    cleanupResources();

    try {
      const stream = await acquireMicrophoneStream();
      streamRef.current = stream;
      vadRef.current = createVoiceActivityMonitor(stream);

      const abortController = new AbortController();
      loopAbortRef.current = abortController;

      dispatchSafe({ type: "ENABLE" });
      void wakeLoop(abortController.signal);
    } catch (err) {
      const message =
        err instanceof Error ? err.message : "Microphone access was denied.";
      setError(message);
      callbacksRef.current.onError?.(message);
      dispatchSafe({ type: "ERROR" });
      cleanupResources();
    }
  }, [cleanupResources, dispatchSafe, wakeLoop]);

  const stopListening = useCallback(() => {
    cleanupResources();
    sessionGuardRef.current.resetWakeDebounce();
    dispatchSafe({ type: "DISABLE" });
  }, [cleanupResources, dispatchSafe]);

  const setEnabled = useCallback(
    (value: boolean) => {
      setEnabledState(value);
      if (!value) {
        stopListening();
      }
    },
    [stopListening],
  );

  useEffect(() => {
    if (!enabled) {
      return;
    }
    void startListening();
    return () => {
      cleanupResources();
    };
  }, [enabled, startListening, cleanupResources]);

  return {
    enabled,
    state,
    error,
    setEnabled,
  };
}
