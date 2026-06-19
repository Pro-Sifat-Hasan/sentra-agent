"""Offline STT via sherpa-onnx NeMo Parakeet-TDT-CTC-0.11B.

Model: sherpa-onnx-nemo-parakeet_tdt_ctc_110m-en-36000-int8
Download:
    wget https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/\
sherpa-onnx-nemo-parakeet_tdt_ctc_110m-en-36000-int8.tar.bz2
    tar xvf sherpa-onnx-nemo-parakeet_tdt_ctc_110m-en-36000-int8.tar.bz2
"""

from __future__ import annotations

import io
import wave
from collections.abc import AsyncGenerator
from pathlib import Path

import numpy as np
from loguru import logger
from pipecat.frames.frames import ErrorFrame, Frame, TranscriptionFrame
from pipecat.services.stt_service import SegmentedSTTService
from pipecat.transcriptions.language import Language
from pipecat.utils.time import time_now_iso8601

from sentra.core.config import ParakeetConfig


class ParakeetSTTService(SegmentedSTTService):
    """Pipecat-compatible offline STT using Parakeet-TDT-CTC 0.11B via sherpa-onnx.

    Inherits SegmentedSTTService so it integrates with pipecat's VAD pipeline:
    audio accumulates while the user speaks, then run_stt() is called once per turn.
    """

    def __init__(self, config: ParakeetConfig, **kwargs) -> None:
        super().__init__(sample_rate=16000, **kwargs)

        try:
            import sherpa_onnx
        except ImportError as exc:
            raise ImportError(
                "sherpa-onnx is required for the Parakeet STT provider. "
                "Install it with: uv pip install 'sentra[parakeet]'"
            ) from exc

        model_dir = Path(config.model_dir)
        model_path = model_dir / "model.int8.onnx"
        tokens_path = model_dir / "tokens.txt"

        if not model_path.exists():
            raise FileNotFoundError(
                f"Parakeet model not found at {model_path}. "
                f"Download it with:\n"
                f"  wget https://github.com/k2-fsa/sherpa-onnx/releases/download/"
                f"asr-models/sherpa-onnx-nemo-parakeet_tdt_ctc_110m-en-36000-int8.tar.bz2\n"
                f"  tar xvf sherpa-onnx-nemo-parakeet_tdt_ctc_110m-en-36000-int8.tar.bz2\n"
                f"Then set parakeet.model_dir in config.yaml."
            )

        self._recognizer = sherpa_onnx.OfflineRecognizer.from_nemo_ctc(
            model=str(model_path),
            tokens=str(tokens_path),
            num_threads=config.num_threads,
            sample_rate=16000,
            feature_dim=80,
            decoding_method=config.decoding_method,
            debug=config.debug,
        )
        logger.info(f"Parakeet STT loaded from {model_dir}")

    def can_generate_metrics(self) -> bool:
        return True

    async def run_stt(self, audio: bytes) -> AsyncGenerator[Frame, None]:
        """Transcribe a single speech segment (called once per user turn by VAD)."""
        try:
            await self.start_processing_metrics()

            samples = _wav_bytes_to_float32(audio)
            if samples.size == 0:
                await self.stop_processing_metrics()
                return

            stream = self._recognizer.create_stream()
            stream.accept_waveform(16000, samples)
            self._recognizer.decode_streams([stream])
            text = stream.result.text.strip()

            await self.stop_processing_metrics()

            if text:
                logger.debug(f"Parakeet transcription: [{text}]")
                yield TranscriptionFrame(text, self._user_id, time_now_iso8601())
            else:
                logger.debug("Parakeet returned empty transcription")

        except Exception as exc:
            yield ErrorFrame(error=f"Parakeet STT error: {exc}")


def _wav_bytes_to_float32(audio: bytes) -> np.ndarray:
    """Convert raw WAV bytes (16-bit mono PCM) to float32 samples in [-1, 1]."""
    with wave.open(io.BytesIO(audio)) as wf:
        raw = wf.readframes(wf.getnframes())
    samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    return samples
