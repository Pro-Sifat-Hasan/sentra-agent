"""Local Piper TTS provider (CLI subprocess)."""

from __future__ import annotations

import subprocess
import tempfile
from importlib import import_module
from pathlib import Path
from typing import Protocol, cast

from sentra.core.config import TTSConfig
from sentra.providers.base import TTSProvider


class _SoundFileModule(Protocol):
    def read(self, file: str, dtype: str = "float32") -> tuple[object, int]: ...


class _SoundDeviceModule(Protocol):
    def play(self, data: object, samplerate: int) -> None: ...
    def wait(self) -> None: ...


sf = cast(_SoundFileModule, import_module("soundfile"))
sd = cast(_SoundDeviceModule, import_module("sounddevice"))


class PiperTTSProvider(TTSProvider):
    def __init__(self, config: TTSConfig) -> None:
        self._config = config

    def synthesize_to_file(self, text: str) -> Path:
        if not self._config.model_path:
            raise RuntimeError("Piper voice not configured. Set it in the Sentra CLI: Configure TTS.")

        temp_dir = Path(tempfile.mkdtemp(prefix="sentra_tts_"))
        output_path = temp_dir / "output.wav"

        command = [
            self._config.piper_path,
            "--model", self._config.model_path,
            "--output_file", str(output_path),
        ]
        if self._config.speaker_id is not None:
            command += ["--speaker", str(self._config.speaker_id)]

        subprocess.run(command, input=text.encode("utf-8"), check=True)
        return output_path

    def play(self, audio_path: Path) -> None:
        data, samplerate = sf.read(str(audio_path), dtype="float32")
        sd.play(data, samplerate)
        sd.wait()

    def speak(self, text: str) -> None:
        audio_path = self.synthesize_to_file(text)
        self.play(audio_path)
