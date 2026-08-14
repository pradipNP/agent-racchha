import { useCallback, useRef, useState } from "react";

import { executeCommand, transcribeAudio } from "@/api/backendClient";
import type { CommandResponse, VoiceFlowState } from "@/types/backend";

export interface VoiceCommandPipelineCallbacks {
  onRecognizedText?: (text: string) => void;
  onCommandResult?: (result: CommandResponse) => void;
  onError?: (message: string) => void;
}

/** Shared transcribe → /command pipeline used by push-to-talk and toggle listening. */
export async function runVoiceCommandPipeline(
  audioBlob: Blob | null,
  callbacks: VoiceCommandPipelineCallbacks = {},
): Promise<VoiceFlowState> {
  if (!audioBlob || audioBlob.size === 0) {
    return "idle";
  }

  try {
    const transcription = await transcribeAudio(audioBlob);
    callbacks.onRecognizedText?.(transcription.text);

    const result = await executeCommand(transcription.text);
    callbacks.onCommandResult?.(result);
    return "idle";
  } catch (err) {
    const message = err instanceof Error ? err.message : "Voice command failed.";
    callbacks.onError?.(message);
    throw err;
  }
}

interface UseVoiceCommandPipelineResult {
  flowState: VoiceFlowState;
  processRecording: (audioBlob: Blob | null) => Promise<void>;
  resetFlowState: () => void;
}

export function useVoiceCommandPipeline(
  callbacks: VoiceCommandPipelineCallbacks = {},
): UseVoiceCommandPipelineResult {
  const [flowState, setFlowState] = useState<VoiceFlowState>("idle");
  const callbacksRef = useRef(callbacks);
  callbacksRef.current = callbacks;

  const resetFlowState = useCallback(() => {
    setFlowState("idle");
  }, []);

  const processRecording = useCallback(async (audioBlob: Blob | null) => {
    if (!audioBlob || audioBlob.size === 0) {
      return;
    }

    try {
      setFlowState("transcribing");
      const transcription = await transcribeAudio(audioBlob);
      callbacksRef.current.onRecognizedText?.(transcription.text);

      setFlowState("executing");
      const result = await executeCommand(transcription.text);
      callbacksRef.current.onCommandResult?.(result);
      setFlowState("idle");
    } catch (err) {
      const message = err instanceof Error ? err.message : "Voice command failed.";
      callbacksRef.current.onError?.(message);
      setFlowState("error");
      throw err;
    }
  }, []);

  return {
    flowState,
    processRecording,
    resetFlowState,
  };
}
