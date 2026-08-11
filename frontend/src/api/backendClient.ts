import type {
  BackendStatusResponse,
  CommandResponse,
  SpeechTranscriptionResponse,
} from "@/types/backend";

const BACKEND_BASE_URL =
  import.meta.env.VITE_BACKEND_URL ?? "http://127.0.0.1:8000";

export async function fetchBackendStatus(): Promise<BackendStatusResponse> {
  const response = await fetch(`${BACKEND_BASE_URL}/`, {
    method: "GET",
    headers: {
      Accept: "application/json",
    },
  });

  if (!response.ok) {
    throw new Error(`Backend responded with status ${response.status}`);
  }

  return response.json() as Promise<BackendStatusResponse>;
}

export async function executeCommand(
  command: string,
): Promise<CommandResponse> {
  const response = await fetch(`${BACKEND_BASE_URL}/command`, {
    method: "POST",
    headers: {
      Accept: "application/json",
      "Content-Type": "application/json",
    },
    body: JSON.stringify({ command }),
  });

  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || `Command failed with status ${response.status}`);
  }

  return response.json() as Promise<CommandResponse>;
}

export async function transcribeAudio(
  audioBlob: Blob,
): Promise<SpeechTranscriptionResponse> {
  const formData = new FormData();
  const mimeType = audioBlob.type || "audio/webm";
  const extension = mimeType.includes("ogg") ? "ogg" : "webm";
  const audioFile = new File([audioBlob], `recording.${extension}`, {
    type: mimeType,
  });

  formData.append("audio", audioFile);

  const response = await fetch(`${BACKEND_BASE_URL}/speech/transcribe`, {
    method: "POST",
    body: formData,
  });

  if (!response.ok) {
    const payload = (await response.json()) as { detail?: string };
    throw new Error(payload.detail ?? `Transcription failed (${response.status})`);
  }

  return response.json() as Promise<SpeechTranscriptionResponse>;
}
