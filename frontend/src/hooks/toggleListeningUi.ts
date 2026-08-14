import type { ToggleListeningPhase } from "@/hooks/useToggleListening";

/** Pure helper for mic button label — keeps UI state logic testable without a browser. */
export function getToggleMicLabel(
  listeningEnabled: boolean,
  listeningPhase: ToggleListeningPhase,
  flowState: "idle" | "transcribing" | "executing" | "error" | "recording",
): string {
  if (!listeningEnabled) {
    return "Tap to Listen";
  }
  if (listeningPhase === "recording") {
    return "Recording...";
  }
  if (
    listeningPhase === "processing" ||
    flowState === "transcribing" ||
    flowState === "executing"
  ) {
    return "Processing...";
  }
  return "Listening...";
}
