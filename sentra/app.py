from __future__ import annotations

import logging
import time
from pathlib import Path

import keyboard

from sentra.audio import AudioRecorder
from sentra.audit import AuditLogger, AuditEvent
from sentra.config import load_config
from sentra.llm import build_llm
from sentra.pipeline import AssistantPipeline
from sentra.stt import STTEngine
from sentra.tools import build_tool_registry
from sentra.tts import TTSEngine


def main() -> None:
    logging.basicConfig(level=logging.INFO)
    config_path = Path("config.yaml")
    config = load_config(config_path)

    audit = AuditLogger(Path("logs/audit.jsonl"))
    audit.log(AuditEvent(event_type="startup", message="Assistant starting."))

    recorder = AudioRecorder(config.audio)
    stt = STTEngine(config.stt)
    tts = TTSEngine(config.tts)
    llm = build_llm(config.llm)
    tools = build_tool_registry(config)

    pipeline = AssistantPipeline(
        config=config,
        llm=llm,
        tools=tools,
        audit=audit,
        speak=tts.speak,
    )

    hotkey = config.hotkey.push_to_talk_key
    print(f"Push-to-talk ready. Hold '{hotkey}' to speak.")

    while True:
        keyboard.wait(hotkey)
        started = time.time()
        print("Listening...")

        def should_continue() -> bool:
            return keyboard.is_pressed(hotkey)

        try:
            audio_path = recorder.record_while(should_continue)
        except RuntimeError:
            continue

        stt_start = time.time()
        stt_result = stt.transcribe(str(audio_path))
        stt_ms = int((time.time() - stt_start) * 1000)

        audit.log(
            AuditEvent(
                event_type="stt_result",
                message="STT completed.",
                data={"text": stt_result.text, "latency_ms": stt_ms},
            )
        )

        if not stt_result.text:
            continue

        print(f"You: {stt_result.text}")
        pipeline.handle_user_text(stt_result.text)
        total_ms = int((time.time() - started) * 1000)
        audit.log(
            AuditEvent(
                event_type="turn_complete",
                message="Turn completed.",
                data={"total_ms": total_ms},
            )
        )
