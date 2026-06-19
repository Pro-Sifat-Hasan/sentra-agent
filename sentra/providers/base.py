"""Abstract base classes for all Sentra providers.

Adding a new provider:
  1. Subclass the relevant ABC (STTProvider, TTSProvider, LLMProvider).
  2. Place it under the matching sub-package (stt/, tts/, llm/).
  3. Wire it up in factory.py.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class STTResult:
    text: str
    language: Optional[str] = None


@dataclass
class TTSResult:
    audio_path: str


@dataclass
class LLMResponse:
    assistant_text: str
    tool_calls: List[Dict[str, Any]] = field(default_factory=list)


class STTProvider(ABC):
    """Transcribes audio files to text."""

    @abstractmethod
    def transcribe(self, audio_path: str) -> STTResult: ...


class TTSProvider(ABC):
    """Synthesises speech from text."""

    @abstractmethod
    def speak(self, text: str) -> None: ...


class LLMProvider(ABC):
    """Generates assistant responses from user text."""

    @abstractmethod
    def generate(self, user_text: str) -> LLMResponse: ...
