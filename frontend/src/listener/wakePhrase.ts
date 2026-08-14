import { DEFAULT_WAKE_PHRASES } from "@/listener/listenerConfig";

/** Normalize spoken text for wake-phrase matching. */
export function normalizeWakeText(text: string): string {
  return text
    .toLowerCase()
    .replace(/[^\p{L}\p{N}\s]/gu, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function phrasePattern(phrase: string): RegExp {
  const escaped = phrase.trim().replace(/\s+/g, "\\s+");
  return new RegExp(`\\b${escaped}\\b`, "iu");
}

/** Return true when transcript contains a configured wake phrase. */
export function containsWakePhrase(
  text: string,
  phrases: readonly string[] = DEFAULT_WAKE_PHRASES,
): boolean {
  const normalized = normalizeWakeText(text);
  if (!normalized) {
    return false;
  }
  return phrases.some((phrase) => phrasePattern(normalizeWakeText(phrase)).test(normalized));
}

/** Strip wake phrase(s) from transcript and return remaining command text. */
export function extractCommandAfterWake(
  text: string,
  phrases: readonly string[] = DEFAULT_WAKE_PHRASES,
): string {
  let remainder = normalizeWakeText(text);
  const sorted = [...phrases].sort((a, b) => b.length - a.length);

  for (const phrase of sorted) {
    remainder = remainder.replace(phrasePattern(normalizeWakeText(phrase)), " ");
  }

  return remainder.replace(/\s+/g, " ").trim();
}

/** Parse wake probe transcript into wake detection + optional inline command. */
export function parseWakeTranscript(
  text: string,
  phrases: readonly string[] = DEFAULT_WAKE_PHRASES,
): { wakeDetected: boolean; commandText: string } {
  const wakeDetected = containsWakePhrase(text, phrases);
  const commandText = wakeDetected ? extractCommandAfterWake(text, phrases) : "";
  return { wakeDetected, commandText };
}
