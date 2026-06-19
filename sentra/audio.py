from __future__ import annotations

import queue
import tempfile
from pathlib import Path
from typing import Callable

import numpy as np
import sounddevice as sd
import soundfile as sf

from sentra.config import AudioConfig


class AudioRecorder:
    def __init__(self, config: AudioConfig) -> None:
        self.config = config

    def record_while(self, should_continue: Callable[[], bool]) -> Path:
        frames: list[np.ndarray] = []
        q: queue.Queue[np.ndarray] = queue.Queue()

        def callback(indata, _frames, _time, status):  # type: ignore[override]
            if status:
                return
            q.put(indata.copy())

        with sd.InputStream(
            samplerate=self.config.sample_rate_hz,
            channels=self.config.channels,
            dtype=self.config.dtype,
            callback=callback,
        ):
            while should_continue():
                try:
                    frames.append(q.get(timeout=0.1))
                except queue.Empty:
                    continue

        if not frames:
            raise RuntimeError("No audio captured.")

        data = np.concatenate(frames, axis=0)
        temp_dir = Path(tempfile.mkdtemp(prefix="sentra_audio_"))
        audio_path = temp_dir / "input.wav"
        sf.write(
            str(audio_path),
            data,
            self.config.sample_rate_hz,
            subtype="PCM_16",
        )
        return audio_path
