import { useCallback, useEffect, useRef, useState } from "react";

import { recordUntilSilenceOrTimeout } from "@/audio/audioRecorder";
import {
  acquireMicrophoneStream,
  releaseMicrophoneStream,
  sleep,
} from "@/audio/microphone";
import { createVoiceActivityMonitor } from "@/audio/voiceActivity";
import {
  COMMAND_CAPTURE_TIMEOUT_MS,
  COMMAND_SILENCE_DURATION_MS,
  POST_TTS_COOLDOWN_MS,
} from "@/listener/listenerConfig";

export type ToggleListeningPhase = "off" | "listening" | "recording" | "processing";

export interface ToggleListeningCallbacks {
  onProcessRecording: (blob: Blob) => Promise<void>;
  onError?: (message: string) => void;
}

interface UseToggleListeningResult {
  enabled: boolean;
  phase: ToggleListeningPhase;
  error: string | null;
  toggle: () => void;
  setEnabled: (value: boolean) => void;
}

export function useToggleListening(
  callbacks: ToggleListeningCallbacks,
): UseToggleListeningResult {
  const [enabled, setEnabledState] = useState(false);
  const [phase, setPhase] = useState<ToggleListeningPhase>("off");
  const [error, setError] = useState<string | null>(null);

  const callbacksRef = useRef(callbacks);
  callbacksRef.current = callbacks;

  const enabledRef = useRef(enabled);
  enabledRef.current = enabled;

  const streamRef = useRef<MediaStream | null>(null);
  const vadRef = useRef<ReturnType<typeof createVoiceActivityMonitor> | null>(null);
  const loopAbortRef = useRef<AbortController | null>(null);
  const processingRef = useRef(false);

  const cleanupResources = useCallback(() => {
    loopAbortRef.current?.abort();
    loopAbortRef.current = null;
    vadRef.current?.dispose();
    vadRef.current = null;
    releaseMicrophoneStream(streamRef.current);
    streamRef.current = null;
    processingRef.current = false;
  }, []);

  const listenLoop = useCallback(async (signal: AbortSignal) => {
    while (enabledRef.current && !signal.aborted) {
      const stream = streamRef.current;
      const vad = vadRef.current;
      if (!stream || !vad) {
        break;
      }

      if (processingRef.current) {
        await sleep(100, signal);
        continue;
      }

      setPhase("listening");

      try {
        await vad.waitForSpeech(signal);
      } catch (err) {
        if (err instanceof DOMException && err.name === "AbortError") {
          return;
        }
        throw err;
      }

      if (!enabledRef.current || signal.aborted) {
        return;
      }

      setPhase("recording");

      let blob: Blob;
      try {
        blob = await recordUntilSilenceOrTimeout({
          stream,
          maxDurationMs: COMMAND_CAPTURE_TIMEOUT_MS,
          waitForSilence: (innerSignal) =>
            vad.waitForSilence(COMMAND_SILENCE_DURATION_MS, innerSignal),
          signal,
        });
      } catch (err) {
        if (err instanceof DOMException && err.name === "AbortError") {
          return;
        }
        throw err;
      }

      if (!enabledRef.current || signal.aborted) {
        return;
      }

      if (blob.size === 0) {
        continue;
      }

      processingRef.current = true;
      setPhase("processing");

      try {
        await callbacksRef.current.onProcessRecording(blob);
      } catch (err) {
        const message =
          err instanceof Error ? err.message : "Voice command processing failed.";
        callbacksRef.current.onError?.(message);
        setError(message);
      } finally {
        processingRef.current = false;
      }

      if (!enabledRef.current || signal.aborted) {
        return;
      }

      setPhase("listening");
      try {
        await sleep(POST_TTS_COOLDOWN_MS, signal);
      } catch (err) {
        if (err instanceof DOMException && err.name === "AbortError") {
          return;
        }
      }
    }
  }, []);

  const startListening = useCallback(async () => {
    setError(null);
    cleanupResources();

    try {
      const stream = await acquireMicrophoneStream();
      streamRef.current = stream;
      vadRef.current = createVoiceActivityMonitor(stream);

      const abortController = new AbortController();
      loopAbortRef.current = abortController;

      setPhase("listening");
      void listenLoop(abortController.signal);
    } catch (err) {
      const message =
        err instanceof Error ? err.message : "Microphone access was denied.";
      setError(message);
      callbacksRef.current.onError?.(message);
      setPhase("off");
      cleanupResources();
      setEnabledState(false);
    }
  }, [cleanupResources, listenLoop]);

  const stopListening = useCallback(() => {
    enabledRef.current = false;
    cleanupResources();
    setPhase("off");
  }, [cleanupResources]);

  const setEnabled = useCallback(
    (value: boolean) => {
      setEnabledState(value);
      if (!value) {
        stopListening();
      }
    },
    [stopListening],
  );

  const toggle = useCallback(() => {
    setEnabledState((current) => {
      const next = !current;
      if (!next) {
        stopListening();
      }
      return next;
    });
  }, [stopListening]);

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
    phase,
    error,
    toggle,
    setEnabled,
  };
}
