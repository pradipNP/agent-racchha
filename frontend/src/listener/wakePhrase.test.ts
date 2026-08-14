import { describe, expect, it } from "vitest";

import {
  containsWakePhrase,
  extractCommandAfterWake,
  parseWakeTranscript,
} from "@/listener/wakePhrase";

describe("wakePhrase", () => {
  it("detects default wake phrase variations", () => {
    expect(containsWakePhrase("Racchha Gurubhai")).toBe(true);
    expect(containsWakePhrase("rachha gurubhai")).toBe(true);
    expect(containsWakePhrase("raccha gurubhai")).toBe(true);
    expect(containsWakePhrase("racchha")).toBe(true);
    expect(containsWakePhrase("Chrome kholo")).toBe(false);
  });

  it("extracts inline command after wake phrase", () => {
    expect(extractCommandAfterWake("Racchha Gurubhai Chrome kholo")).toBe(
      "chrome kholo",
    );
  });

  it("parses wake-only and wake-plus-command transcripts", () => {
    expect(parseWakeTranscript("Racchha Gurubhai")).toEqual({
      wakeDetected: true,
      commandText: "",
    });
    expect(parseWakeTranscript("Racchha Gurubhai Chrome kholo")).toEqual({
      wakeDetected: true,
      commandText: "chrome kholo",
    });
  });

  it("supports multi-step hinglish command after wake phrase", () => {
    const parsed = parseWakeTranscript(
      "Racchha Gurubhai Chrome kholo YouTube kholo ghazal search karo",
    );
    expect(parsed.wakeDetected).toBe(true);
    expect(parsed.commandText).toContain("chrome kholo");
    expect(parsed.commandText).toContain("ghazal search karo");
  });
});
