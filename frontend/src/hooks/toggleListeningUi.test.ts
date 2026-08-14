import { describe, expect, it } from "vitest";

import { getToggleMicLabel } from "@/hooks/toggleListeningUi";

describe("getToggleMicLabel", () => {
  it("shows inactive label when listening is off", () => {
    expect(getToggleMicLabel(false, "off", "idle")).toBe("Tap to Listen");
  });

  it("shows listening label when enabled and waiting for speech", () => {
    expect(getToggleMicLabel(true, "listening", "idle")).toBe("Listening...");
  });

  it("shows recording label while capturing speech", () => {
    expect(getToggleMicLabel(true, "recording", "idle")).toBe("Recording...");
  });

  it("shows processing label during transcription or command execution", () => {
    expect(getToggleMicLabel(true, "processing", "idle")).toBe("Processing...");
    expect(getToggleMicLabel(true, "listening", "transcribing")).toBe("Processing...");
    expect(getToggleMicLabel(true, "listening", "executing")).toBe("Processing...");
  });
});
