import {
  VAD_CHECK_INTERVAL_MS,
  VAD_SPEECH_THRESHOLD,
} from "@/listener/listenerConfig";
import { sleep } from "@/audio/microphone";

export interface VoiceActivityMonitor {
  getLevel: () => number;
  waitForSpeech: (signal?: AbortSignal) => Promise<void>;
  waitForSilence: (
    silenceDurationMs: number,
    signal?: AbortSignal,
  ) => Promise<void>;
  dispose: () => void;
}

/** Local voice-activity detection using Web Audio API (no cloud). */
export function createVoiceActivityMonitor(
  stream: MediaStream,
  threshold = VAD_SPEECH_THRESHOLD,
  checkIntervalMs = VAD_CHECK_INTERVAL_MS,
): VoiceActivityMonitor {
  const audioContext = new AudioContext();
  const source = audioContext.createMediaStreamSource(stream);
  const analyser = audioContext.createAnalyser();
  analyser.fftSize = 2048;
  source.connect(analyser);
  const data = new Uint8Array(analyser.fftSize);

  const getLevel = (): number => {
    analyser.getByteTimeDomainData(data);
    let sumSquares = 0;
    for (const sample of data) {
      const centered = (sample - 128) / 128;
      sumSquares += centered * centered;
    }
    return Math.sqrt(sumSquares / data.length);
  };

  const waitForSpeech = async (signal?: AbortSignal): Promise<void> => {
    while (true) {
      if (signal?.aborted) {
        throw new DOMException("Aborted", "AbortError");
      }
      if (getLevel() >= threshold) {
        return;
      }
      await sleep(checkIntervalMs, signal);
    }
  };

  const waitForSilence = async (
    silenceDurationMs: number,
    signal?: AbortSignal,
  ): Promise<void> => {
    let silentSince: number | null = null;
    while (true) {
      if (signal?.aborted) {
        throw new DOMException("Aborted", "AbortError");
      }
      const now = Date.now();
      if (getLevel() < threshold) {
        silentSince = silentSince ?? now;
        if (now - silentSince >= silenceDurationMs) {
          return;
        }
      } else {
        silentSince = null;
      }
      await sleep(checkIntervalMs, signal);
    }
  };

  const dispose = (): void => {
    source.disconnect();
    analyser.disconnect();
    void audioContext.close();
  };

  return { getLevel, waitForSpeech, waitForSilence, dispose };
}
