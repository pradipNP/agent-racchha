import { beforeEach, describe, expect, it, vi } from "vitest";

import { executeCommand, transcribeAudio } from "@/api/backendClient";
import { runVoiceCommandPipeline } from "@/hooks/useVoiceCommandPipeline";

vi.mock("@/api/backendClient", () => ({
  transcribeAudio: vi.fn(),
  executeCommand: vi.fn(),
}));

describe("runVoiceCommandPipeline", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("returns idle for empty audio without calling backend APIs", async () => {
    const result = await runVoiceCommandPipeline(new Blob([]));

    expect(result).toBe("idle");
    expect(transcribeAudio).not.toHaveBeenCalled();
    expect(executeCommand).not.toHaveBeenCalled();
  });

  it("transcribes audio then executes the recognized command", async () => {
    vi.mocked(transcribeAudio).mockResolvedValue({ text: "open chrome" });
    vi.mocked(executeCommand).mockResolvedValue({
      plugin: "ChromePlugin",
      status: "success",
      message: "Chrome is running.",
    });

    const onRecognizedText = vi.fn();
    const onCommandResult = vi.fn();
    const blob = new Blob(["audio"], { type: "audio/webm" });

    const result = await runVoiceCommandPipeline(blob, {
      onRecognizedText,
      onCommandResult,
    });

    expect(result).toBe("idle");
    expect(transcribeAudio).toHaveBeenCalledWith(blob);
    expect(executeCommand).toHaveBeenCalledWith("open chrome");
    expect(onRecognizedText).toHaveBeenCalledWith("open chrome");
    expect(onCommandResult).toHaveBeenCalledWith(
      expect.objectContaining({ plugin: "ChromePlugin" }),
    );
  });

  it("reports errors from transcription without executing a command", async () => {
    vi.mocked(transcribeAudio).mockRejectedValue(new Error("Transcription failed"));

    const onError = vi.fn();
    const blob = new Blob(["audio"], { type: "audio/webm" });

    await expect(
      runVoiceCommandPipeline(blob, { onError }),
    ).rejects.toThrow("Transcription failed");

    expect(onError).toHaveBeenCalledWith("Transcription failed");
    expect(executeCommand).not.toHaveBeenCalled();
  });
});
