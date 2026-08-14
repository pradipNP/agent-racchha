import { useEffect, useState } from "react";

import { fetchBackendStatus } from "@/api/backendClient";
import { getToggleMicLabel } from "@/hooks/toggleListeningUi";
import { useToggleListening } from "@/hooks/useToggleListening";
import { useVoiceCommandPipeline } from "@/hooks/useVoiceCommandPipeline";
import type { CommandResponse, ConnectionState } from "@/types/backend";

import "./HomePage.css";

const POLL_INTERVAL_MS = 5000;

export function HomePage() {
  const [connectionState, setConnectionState] =
    useState<ConnectionState>("loading");
  const [recognizedText, setRecognizedText] = useState<string | null>(null);
  const [commandResponse, setCommandResponse] = useState<CommandResponse | null>(
    null,
  );
  const [voiceError, setVoiceError] = useState<string | null>(null);

  const { flowState, processRecording, resetFlowState } = useVoiceCommandPipeline({
    onRecognizedText: (text) => {
      setRecognizedText(text);
      setVoiceError(null);
    },
    onCommandResult: (result) => {
      setCommandResponse(result);
      resetFlowState();
    },
    onError: (message) => {
      setVoiceError(message);
    },
  });

  const {
    enabled: listeningEnabled,
    phase: listeningPhase,
    error: listeningError,
    toggle: toggleListening,
  } = useToggleListening({
    onProcessRecording: processRecording,
    onError: (message) => {
      setVoiceError(message);
    },
  });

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

  const handleMicToggle = () => {
    if (connectionState !== "connected") {
      return;
    }

    if (!listeningEnabled) {
      setVoiceError(null);
      setCommandResponse(null);
    }

    toggleListening();
  };

  const isMicDisabled = connectionState !== "connected";
  const micLabel = getToggleMicLabel(listeningEnabled, listeningPhase, flowState);

  const micButtonClassName = [
    "home-page__mic-button",
    listeningEnabled ? "home-page__mic-button--on" : "",
    listeningPhase === "recording" ? "home-page__mic-button--recording" : "",
    listeningPhase === "processing" ||
    flowState === "transcribing" ||
    flowState === "executing"
      ? "home-page__mic-button--processing"
      : "",
  ]
    .filter(Boolean)
    .join(" ");

  const statusLabel =
    connectionState === "loading"
      ? "Checking..."
      : connectionState === "connected"
        ? "🟢 Connected"
        : "🔴 Disconnected";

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
            className={micButtonClassName}
            disabled={isMicDisabled}
            aria-pressed={listeningEnabled}
            onClick={handleMicToggle}
          >
            <span className="home-page__mic-icon" aria-hidden="true">
              🎤
            </span>
            <span>{micLabel}</span>
          </button>
          <p className="home-page__voice-hint">
            {listeningEnabled
              ? "Speak your command. Tap again to stop listening."
              : "Tap once to start continuous listening."}
          </p>

          {listeningEnabled ? (
            <p className="home-page__listener-status">
              Voice: <strong>ON</strong>
            </p>
          ) : null}

          {listeningError ? (
            <p className="home-page__voice-error">{listeningError}</p>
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
