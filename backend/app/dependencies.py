"""Dependency injection factory for core backend components."""

from __future__ import annotations

from functools import lru_cache

from app.core.command_engine.command_engine import CommandEngine
from app.core.command_engine.decomposer import CommandDecomposer
from app.core.command_engine.parser import CommandParser
from app.core.command_engine.registry import CommandRegistry
from app.core.context.context_engine import ContextEngine
from app.core.events.event_bus import EventBus
from app.core.intent.ai_resolver import AiIntentResolver
from app.core.intent.fallback import FallbackIntentResolver
from app.core.intent.passthrough import PassthroughIntentResolver
from app.core.logger.logger import get_logger
from app.core.nlp.processor import RuleBasedLanguageProcessor
from app.core.plugins.plugin_manager import PluginManager
from app.core.plugins.plugin_registry import PluginRegistry
from app.services.command_service import CommandService
from app.services.plugin_service import PluginService
from app.services.speech_service import SpeechService
from app.services.tts_service import TTSService


@lru_cache
def get_event_bus() -> EventBus:
    bus = EventBus()
    logger = get_logger("app.events")

    bus.subscribe(
        CommandEngine.COMMAND_RECEIVED,
        lambda command: logger.info("Event: command received — %s", command.raw),
    )
    bus.subscribe(
        CommandEngine.COMMAND_EXECUTED,
        lambda result: logger.info(
            "Event: command executed — plugin=%s status=%s",
            result.plugin,
            result.status,
        ),
    )
    bus.subscribe(
        CommandEngine.COMMAND_FAILED,
        lambda exc: logger.error("Event: command failed — %s", exc),
    )

    return bus


@lru_cache
def get_plugin_manager() -> PluginManager:
    return PluginManager(auto_discover=True)


@lru_cache
def get_plugin_registry() -> PluginRegistry:
    return PluginRegistry(plugin_manager=get_plugin_manager())


@lru_cache
def get_command_registry() -> CommandRegistry:
    registry = CommandRegistry()

    for metadata in get_plugin_manager().list_metadata():
        registry.register_from_supported_commands(
            plugin_name=metadata.name,
            supported_commands=list(metadata.supported_commands),
        )

    return registry


@lru_cache
def get_context_engine() -> ContextEngine:
    return ContextEngine()


@lru_cache
def get_language_processor() -> RuleBasedLanguageProcessor:
    return RuleBasedLanguageProcessor()


@lru_cache
def get_command_engine() -> CommandEngine:
    return CommandEngine(
        parser=CommandParser(),
        registry=get_command_registry(),
        plugin_manager=get_plugin_manager(),
        event_bus=get_event_bus(),
    )


@lru_cache
def get_command_decomposer() -> CommandDecomposer:
    return CommandDecomposer()


@lru_cache
def get_tts_synthesizer():
    """Lazy import keeps TTS engine out of module-level dependency loading."""
    from app.core.speech.synthesizer import WindowsSapiSynthesizer

    return WindowsSapiSynthesizer()


def get_tts_service() -> TTSService:
    return TTSService(synthesizer=get_tts_synthesizer())


@lru_cache
def get_passthrough_intent_resolver() -> PassthroughIntentResolver:
    return PassthroughIntentResolver()


@lru_cache
def get_gemini_intent_provider():
    """Lazy import keeps Gemini SDK out of module-level dependency loading."""
    from app.core.intent.gemini_provider import GeminiIntentProvider

    return GeminiIntentProvider()


@lru_cache
def get_ai_intent_resolver() -> AiIntentResolver:
    return AiIntentResolver(provider=get_gemini_intent_provider())


@lru_cache
def get_intent_resolver() -> FallbackIntentResolver:
    return FallbackIntentResolver(
        primary=get_ai_intent_resolver(),
        fallback=get_passthrough_intent_resolver(),
    )


def get_command_service() -> CommandService:
    return CommandService(
        command_engine=get_command_engine(),
        language_processor=get_language_processor(),
        context_engine=get_context_engine(),
        command_registry=get_command_registry(),
        command_decomposer=get_command_decomposer(),
        intent_resolver=get_intent_resolver(),
        tts_service=get_tts_service(),
    )


def get_plugin_service() -> PluginService:
    return PluginService(plugin_registry=get_plugin_registry())


@lru_cache
def get_speech_recognizer():
    """Lazy import keeps speech engine out of module-level dependency loading."""
    from app.core.speech.recognizer import SpeechRecognitionAdapter

    return SpeechRecognitionAdapter()


def get_speech_service() -> SpeechService:
    return SpeechService(recognizer=get_speech_recognizer())


def shutdown_plugins() -> None:
    get_plugin_manager().shutdown_all()
