"""Local Whisper STT provider via faster-whisper."""

from __future__ import annotations

from faster_whisper import WhisperModel

from sentra.core.config import STTConfig
from sentra.providers.base import STTProvider, STTResult


class WhisperSTTProvider(STTProvider):
    def __init__(self, config: STTConfig) -> None:
        self._model = WhisperModel(
            config.model_size,
            device=config.device,
            compute_type=config.compute_type,
        )
        self._language = config.language

    def transcribe(self, audio_path: str) -> STTResult:
        segments, info = self._model.transcribe(
            audio_path,
            language=self._language,
            beam_size=1,
        )
        text = "".join(segment.text for segment in segments).strip()
        return STTResult(text=text, language=info.language)
