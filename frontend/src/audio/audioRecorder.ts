import { getSupportedMimeType } from "@/audio/microphone";

/** Record a fixed-duration audio chunk from an open microphone stream. */
export function recordFixedDuration(
  stream: MediaStream,
  durationMs: number,
  signal?: AbortSignal,
): Promise<Blob> {
  return new Promise((resolve, reject) => {
    if (signal?.aborted) {
      reject(new DOMException("Aborted", "AbortError"));
      return;
    }

    const chunks: Blob[] = [];
    const mimeType = getSupportedMimeType();
    const recorder = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);

    const cleanup = (): void => {
      signal?.removeEventListener("abort", onAbort);
      window.clearTimeout(timerId);
    };

    const onAbort = (): void => {
      if (recorder.state !== "inactive") {
        recorder.stop();
      }
      cleanup();
      reject(new DOMException("Aborted", "AbortError"));
    };

    recorder.ondataavailable = (event) => {
      if (event.data.size > 0) {
        chunks.push(event.data);
      }
    };

    recorder.onerror = () => {
      cleanup();
      reject(new Error("Audio recording failed."));
    };

    recorder.onstop = () => {
      cleanup();
      resolve(
        new Blob(chunks, {
          type: recorder.mimeType || mimeType || "audio/webm",
        }),
      );
    };

    signal?.addEventListener("abort", onAbort, { once: true });
    recorder.start();

    const timerId = window.setTimeout(() => {
      if (recorder.state !== "inactive") {
        recorder.stop();
      }
    }, durationMs);
  });
}

/** Record until silence or max duration, whichever comes first. */
export async function recordUntilSilenceOrTimeout(options: {
  stream: MediaStream;
  maxDurationMs: number;
  waitForSilence: (signal?: AbortSignal) => Promise<void>;
  signal?: AbortSignal;
}): Promise<Blob> {
  const { stream, maxDurationMs, waitForSilence, signal } = options;

  return new Promise((resolve, reject) => {
    if (signal?.aborted) {
      reject(new DOMException("Aborted", "AbortError"));
      return;
    }

    const chunks: Blob[] = [];
    const mimeType = getSupportedMimeType();
    const recorder = new MediaRecorder(stream, mimeType ? { mimeType } : undefined);
    let settled = false;

    const cleanup = (): void => {
      window.clearTimeout(maxTimerId);
      signal?.removeEventListener("abort", onAbort);
    };

    const finish = (blob: Blob): void => {
      if (settled) {
        return;
      }
      settled = true;
      cleanup();
      resolve(blob);
    };

    const fail = (error: unknown): void => {
      if (settled) {
        return;
      }
      settled = true;
      cleanup();
      reject(error);
    };

    const onAbort = (): void => {
      if (recorder.state !== "inactive") {
        recorder.stop();
      }
      fail(new DOMException("Aborted", "AbortError"));
    };

    recorder.ondataavailable = (event) => {
      if (event.data.size > 0) {
        chunks.push(event.data);
      }
    };

    recorder.onerror = () => {
      fail(new Error("Audio recording failed."));
    };

    recorder.onstop = () => {
      finish(
        new Blob(chunks, {
          type: recorder.mimeType || mimeType || "audio/webm",
        }),
      );
    };

    signal?.addEventListener("abort", onAbort, { once: true });
    recorder.start();

    const maxTimerId = window.setTimeout(() => {
      if (recorder.state !== "inactive") {
        recorder.stop();
      }
    }, maxDurationMs);

    void waitForSilence(signal)
      .then(() => {
        if (recorder.state !== "inactive") {
          recorder.stop();
        }
      })
      .catch((error) => {
        if (recorder.state !== "inactive") {
          recorder.stop();
        }
        fail(error);
      });
  });
}
