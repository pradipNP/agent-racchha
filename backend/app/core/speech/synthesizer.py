"""Windows SAPI text-to-speech adapter."""

from __future__ import annotations

from typing import Any

from app.core.logger.logger import get_logger
from app.core.speech.tts_config import (
    TtsConfig,
    normalize_rate_wpm,
    normalize_volume,
    prepare_speech_text,
    resolve_voice_selection,
    wpm_to_sapi_rate,
)

_SPF_IS_XML = 8


class WindowsSapiSynthesizer:
    """
    Speaks text using the Windows Speech API (SAPI5) via pywin32.

    Uses locally installed system voices only; no cloud TTS or paid APIs.
    """

    def __init__(self, config: TtsConfig | None = None) -> None:
        self._config = config or TtsConfig()
        self._logger = get_logger(__name__)

    @property
    def config(self) -> TtsConfig:
        return self._config

    def speak(self, text: str) -> None:
        normalized = text.strip()
        if not normalized:
            return

        speaker = self._create_speaker()
        self._apply_voice(speaker)
        self._apply_rate(speaker)
        speaker.Volume = int(round(normalize_volume(self._config.volume) * 100))

        payload = prepare_speech_text(
            normalized,
            enable_pauses=self._config.enable_pauses,
        )
        speak_flags = _SPF_IS_XML if self._config.enable_pauses else 0
        speaker.Speak(payload, speak_flags)

        selected_voice = speaker.Voice.GetDescription()
        self._logger.info(
            "Spoke text via Windows SAPI voice=%s rate_wpm=%s: %s",
            selected_voice,
            normalize_rate_wpm(self._config.rate_wpm),
            normalized,
        )

    @staticmethod
    def _create_speaker() -> Any:
        import win32com.client

        return win32com.client.Dispatch("SAPI.SpVoice")

    def _apply_voice(self, speaker: Any) -> None:
        voices = speaker.GetVoices()
        available_voices: list[tuple[Any, str]] = []
        for index in range(voices.Count):
            voice = voices.Item(index)
            available_voices.append((voice, voice.GetDescription()))

        selection = resolve_voice_selection(
            [description for _, description in available_voices],
            voice_preference=self._config.voice_preference,
        )
        selected = selection.description
        if selected is None:
            return

        if self._config.voice_preference and not selection.preference_matched:
            self._logger.warning(
                "Configured TTS voice '%s' is not installed; using fallback voice '%s'.",
                self._config.voice_preference,
                selected,
            )

        for voice, description in available_voices:
            if description == selected:
                speaker.Voice = voice
                return

    def _apply_rate(self, speaker: Any) -> None:
        speaker.Rate = wpm_to_sapi_rate(self._config.rate_wpm)
