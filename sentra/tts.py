from __future__ import annotations

import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import soundfile as sf
import sounddevice as sd

from sentra.config import TTSConfig


@dataclass
class TTSResult:
    audio_path: Path


class TTSEngine:
    def __init__(self, config: TTSConfig) -> None:
        self._config = config

    def synthesize_to_file(self, text: str) -> TTSResult:
        if not self._config.model_path:
            raise RuntimeError("Piper model_path not set in config.yaml.")

        temp_dir = Path(tempfile.mkdtemp(prefix="sentra_tts_"))
        output_path = temp_dir / "output.wav"

        command = [
            self._config.piper_path,
            "--model",
            self._config.model_path,
            "--output_file",
            str(output_path),
        ]
        if self._config.speaker_id is not None:
            command += ["--speaker", str(self._config.speaker_id)]

        subprocess.run(command, input=text.encode("utf-8"), check=True)
        return TTSResult(audio_path=output_path)

    def play(self, audio_path: Path) -> None:
        data, samplerate = sf.read(str(audio_path), dtype="float32")
        sd.play(data, samplerate)
        sd.wait()

    def speak(self, text: str) -> None:
        result = self.synthesize_to_file(text)
        self.play(result.audio_path)
