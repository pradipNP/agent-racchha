import { useEffect, useState } from "react";

import {
  executeCommand,
  fetchBackendStatus,
  transcribeAudio,
} from "@/api/backendClient";
import { usePushToTalk } from "@/hooks/usePushToTalk";
import type {
  CommandResponse,
  ConnectionState,
  VoiceFlowState,
} from "@/types/backend";

import "./HomePage.css";

const POLL_INTERVAL_MS = 5000;

export function HomePage() {
  const [connectionState, setConnectionState] =
    useState<ConnectionState>("loading");
  const [voiceFlowState, setVoiceFlowState] = useState<VoiceFlowState>("idle");
  const [recognizedText, setRecognizedText] = useState<string | null>(null);
  const [commandResponse, setCommandResponse] = useState<CommandResponse | null>(
    null,
  );
  const [voiceError, setVoiceError] = useState<string | null>(null);

  const { state: recordingState, error: micError, startRecording, stopRecording } =
    usePushToTalk();

  useEffect(() => {
    let isMounted = true;

    const checkBackend = async () => {
      try {
        await fetchBackendStatus();
        if (isMounted) {
          setConnectionState("connected");
        }
      } catch {
        if (isMounted) {
          setConnectionState("disconnected");
        }
      }
    };

    void checkBackend();
    const intervalId = window.setInterval(() => {
      void checkBackend();
    }, POLL_INTERVAL_MS);

    return () => {
      isMounted = false;
      window.clearInterval(intervalId);
    };
  }, []);

  const statusLabel =
    connectionState === "loading"
      ? "Checking..."
      : connectionState === "connected"
        ? "🟢 Connected"
        : "🔴 Disconnected";

  const handleTalkStart = async () => {
    if (connectionState !== "connected" || voiceFlowState === "transcribing") {
      return;
    }

    setVoiceError(null);
    setCommandResponse(null);
    await startRecording();
  };

  const handleTalkStop = async () => {
    if (recordingState !== "recording") {
      return;
    }

    try {
      const audioBlob = await stopRecording();

      if (!audioBlob) {
        setVoiceError("No audio was captured. Hold the button while speaking.");
        setVoiceFlowState("error");
        return;
      }

      setVoiceFlowState("transcribing");
      const transcription = await transcribeAudio(audioBlob);
      setRecognizedText(transcription.text);

      setVoiceFlowState("executing");
      const result = await executeCommand(transcription.text);
      setCommandResponse(result);
      setVoiceFlowState("idle");
    } catch (err) {
      const message = err instanceof Error ? err.message : "Voice command failed.";
      setVoiceError(message);
      setVoiceFlowState("error");
    }
  };

  const isMicDisabled =
    connectionState !== "connected" ||
    voiceFlowState === "transcribing" ||
    voiceFlowState === "executing";

  const micLabel =
    recordingState === "recording"
      ? "Listening..."
      : voiceFlowState === "transcribing"
        ? "Transcribing..."
        : voiceFlowState === "executing"
          ? "Running command..."
          : "Hold to Talk";

  return (
    <main className="home-page">
      <section className="home-page__card">
        <h1 className="home-page__title">रच्छा AI</h1>
        <p className="home-page__version">Version 0.1.0</p>

        <div className="home-page__status">
          <span className="home-page__status-label">Backend Status:</span>
          <span
            className={`home-page__status-value home-page__status-value--${connectionState}`}
          >
            {statusLabel}
          </span>
        </div>

        <div className="home-page__voice">
          <button
            type="button"
            className={`home-page__mic-button ${
              recordingState === "recording" ? "home-page__mic-button--active" : ""
            }`}
            disabled={isMicDisabled}
            onPointerDown={() => {
              void handleTalkStart();
            }}
            onPointerUp={() => {
              void handleTalkStop();
            }}
            onPointerLeave={() => {
              if (recordingState === "recording") {
                void handleTalkStop();
              }
            }}
          >
            <span className="home-page__mic-icon" aria-hidden="true">
              🎤
            </span>
            <span>{micLabel}</span>
          </button>
          <p className="home-page__voice-hint">
            Press and hold to speak a command.
          </p>

          {micError ? (
            <p className="home-page__voice-error">{micError}</p>
          ) : null}
          {voiceError ? (
            <p className="home-page__voice-error">{voiceError}</p>
          ) : null}

          {recognizedText ? (
            <div className="home-page__voice-result">
              <span className="home-page__voice-result-label">Recognized:</span>
              <p>{recognizedText}</p>
            </div>
          ) : null}

          {commandResponse ? (
            <div className="home-page__voice-result">
              <span className="home-page__voice-result-label">Response:</span>
              <p>
                {commandResponse.plugin} — {commandResponse.status}
              </p>
              <p>{commandResponse.message}</p>
            </div>
          ) : null}
        </div>
      </section>
    </main>
  );
}
