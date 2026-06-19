"""Provider factories — build the right implementation from config."""

from __future__ import annotations

from sentra.core.config import LLMConfig, STTConfig, TTSConfig
from sentra.providers.base import LLMProvider, STTProvider, TTSProvider


def build_stt_provider(config: STTConfig) -> STTProvider:
    provider = config.provider.lower().strip()
    if provider == "whisper":
        from sentra.providers.stt.whisper import WhisperSTTProvider
        return WhisperSTTProvider(config)
    raise ValueError(f"Unknown STT provider: {config.provider!r}. Supported: 'whisper'.")


def build_tts_provider(config: TTSConfig) -> TTSProvider:
    from sentra.providers.tts.piper import PiperTTSProvider
    return PiperTTSProvider(config)


def build_llm_provider(config: LLMConfig) -> LLMProvider:
    provider = config.provider.lower().strip()
    if provider == "llama_cpp":
        from sentra.providers.llm.local import LlamaCppLLMProvider
        return LlamaCppLLMProvider(config)
    from sentra.providers.llm.local import RuleBasedLLMProvider
    return RuleBasedLLMProvider()
