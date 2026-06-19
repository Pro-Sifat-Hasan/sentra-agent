from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Dict, List

from sentra.config import LLMConfig


@dataclass
class LLMResponse:
    assistant_text: str
    tool_calls: List[Dict[str, Any]]


class BaseLLM:
    def generate(self, user_text: str) -> LLMResponse:
        raise NotImplementedError


class RuleBasedLLM(BaseLLM):
    def generate(self, user_text: str) -> LLMResponse:
        text = user_text.lower().strip()
        tool_calls: List[Dict[str, Any]] = []

        if "open" in text:
            match = re.search(r"open (.+)", text)
            if match:
                tool_calls.append({"name": "open_app", "args": {"app_name": match.group(1)}})

        if "close" in text:
            match = re.search(r"close (.+)", text)
            if match:
                tool_calls.append({"name": "close_app", "args": {"process_name": match.group(1)}})

        if "focus" in text:
            match = re.search(r"focus (.+)", text)
            if match:
                tool_calls.append({"name": "focus_window", "args": {"window_name": match.group(1)}})

        if "type" in text:
            match = re.search(r"type (.+)", text)
            if match:
                tool_calls.append({"name": "type_text", "args": {"text": match.group(1)}})

        if "timer" in text:
            match = re.search(r"(\d+)\s*minute", text)
            if match:
                tool_calls.append({"name": "start_timer", "args": {"minutes": int(match.group(1))}})

        if "open url" in text or "open website" in text:
            match = re.search(r"(https?://\\S+)", user_text)
            if match:
                tool_calls.append({"name": "open_url", "args": {"url": match.group(1)}})

        assistant_text = "Boss, how can I help?"
        if tool_calls:
            assistant_text = "Boss, got it. Executing your request."

        if "studying" in text or "study" in text:
            assistant_text = "Boss, got it. Let me check your active app."
            tool_calls.insert(0, {"name": "detect_active_app", "args": {"reason": "study_claim"}})

        return LLMResponse(assistant_text=assistant_text, tool_calls=tool_calls)


class LlamaCppLLM(BaseLLM):
    def __init__(self, config: LLMConfig) -> None:
        try:
            from llama_cpp import Llama
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError("llama-cpp-python is not installed.") from exc

        if not config.llama_cpp_model_path:
            raise RuntimeError("llama_cpp_model_path must be set in config.yaml.")

        self._llm = Llama(model_path=config.llama_cpp_model_path)
        self._max_tokens = config.max_tokens

    def generate(self, user_text: str) -> LLMResponse:
        system = (
            "You are a desktop assistant that calls the user 'Boss'. "
            "Return JSON only with keys: assistant_text, tool_calls."
        )
        prompt = (
            f"{system}\n"
            f"User: {user_text}\n"
            "Assistant (JSON):"
        )
        output = self._llm(prompt, max_tokens=self._max_tokens, stop=["\n\n"])
        raw = output["choices"][0]["text"].strip()

        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            return LLMResponse(assistant_text="Boss, I had trouble parsing that. Try again.", tool_calls=[])

        return LLMResponse(
            assistant_text=payload.get("assistant_text", "Boss, ready."),
            tool_calls=payload.get("tool_calls", []),
        )


def build_llm(config: LLMConfig) -> BaseLLM:
    if config.provider == "llama_cpp":
        return LlamaCppLLM(config)
    return RuleBasedLLM()
