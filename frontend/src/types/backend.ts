export interface BackendStatusResponse {
  name: string;
  version: string;
  status: string;
}

export interface CommandResponse {
  plugin: string;
  status: string;
  message: string;
}

export interface SpeechTranscriptionResponse {
  text: string;
}

export type ConnectionState = "connected" | "disconnected" | "loading";

export type VoiceFlowState =
  | "idle"
  | "recording"
  | "transcribing"
  | "executing"
  | "error";

export type { ListenerState } from "@/listener/listenerState";
