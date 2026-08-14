"""Windows OneCore text-to-speech adapter via WinRT SpeechSynthesis."""

from __future__ import annotations

from app.core.logger.logger import get_logger
from app.core.speech.async_runner import run_coroutine_sync
from app.core.speech.tts_config import (
    TtsConfig,
    normalize_rate_wpm,
    normalize_volume,
    prepare_winrt_ssml,
    resolve_voice_selection,
    wpm_to_speaking_rate,
)
from app.core.speech.winrt_storage_compat import ensure_winrt_storage_streams


class OneCoreTtsError(Exception):
    """Raised when OneCore speech synthesis cannot proceed."""


class WindowsOneCoreSynthesizer:
    """
    Speaks text using Windows OneCore voices through WinRT SpeechSynthesis.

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

        run_coroutine_sync(self._speak_async(normalized))

    async def _speak_async(self, text: str) -> None:
        from winrt.system import Object
        from winrt.windows.media.playback import MediaPlayer, MediaPlayerAudioCategory
        from winrt.windows.media.speechsynthesis import SpeechSynthesizer

        synth = SpeechSynthesizer()
        selected_voice = self._apply_voice(synth)
        self._apply_options(synth)

        if self._config.enable_pauses:
            ssml = prepare_winrt_ssml(text, language=selected_voice.language)
            stream = await synth.synthesize_ssml_to_stream_async(ssml)
        else:
            stream = await synth.synthesize_text_to_stream_async(text)

        import asyncio

        playback_finished = asyncio.Event()
        loop = asyncio.get_running_loop()

        def on_media_ended(_sender: MediaPlayer, _args: Object) -> None:
            loop.call_soon_threadsafe(playback_finished.set)

        ensure_winrt_storage_streams()

        player = MediaPlayer()
        player.audio_category = MediaPlayerAudioCategory.SPEECH
        player.set_stream_source(stream)
        player.add_media_ended(on_media_ended)
        player.play()

        await playback_finished.wait()
        player.close()

        self._logger.info(
            "Spoke text via Windows OneCore voice=%s rate_wpm=%s: %s",
            selected_voice.display_name,
            normalize_rate_wpm(self._config.rate_wpm),
            text,
        )

    def _apply_voice(self, synth: object) -> object:
        available = self._get_available_voices()
        if not available:
            raise OneCoreTtsError("No OneCore speech voices are installed.")

        selection = resolve_voice_selection(
            [description for _, description in available],
            voice_preference=self._config.voice_preference,
        )
        selected_description = selection.description
        if selected_description is None:
            raise OneCoreTtsError("No suitable OneCore speech voice could be selected.")

        if self._config.voice_preference and not selection.preference_matched:
            self._logger.warning(
                "Configured TTS voice '%s' is not installed in OneCore; using '%s'.",
                self._config.voice_preference,
                selected_description,
            )

        for voice, description in available:
            if description == selected_description:
                synth.voice = voice
                return voice

        raise OneCoreTtsError(
            f"Selected OneCore voice '{selected_description}' could not be applied."
        )

    @staticmethod
    def _get_available_voices() -> list[tuple[object, str]]:
        from winrt.windows.media.speechsynthesis import SpeechSynthesizer

        voices = SpeechSynthesizer.all_voices
        available: list[tuple[object, str]] = []
        for index in range(voices.size):
            voice = voices[index]
            available.append((voice, voice.display_name))
        return available

    def _apply_options(self, synth: object) -> None:
        options = synth.options
        options.speaking_rate = wpm_to_speaking_rate(self._config.rate_wpm)
        options.audio_volume = normalize_volume(self._config.volume)
