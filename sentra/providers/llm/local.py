"""Local LLM providers: rule-based fallback and llama-cpp-python."""

from __future__ import annotations

import json
import re
from importlib import import_module
from typing import Any, Dict, List

from sentra.core.config import LLMConfig
from sentra.providers.base import LLMProvider, LLMResponse


class RuleBasedLLMProvider(LLMProvider):
    """Simple regex-based fallback when no local model is available."""

    def generate(self, user_text: str) -> LLMResponse:
        text = user_text.lower().strip()
        tool_calls: List[Dict[str, Any]] = []

        if "open" in text:
            m = re.search(r"open (.+)", text)
            if m:
                tool_calls.append({"name": "open_app", "args": {"app_name": m.group(1)}})

        if "close" in text:
            m = re.search(r"close (.+)", text)
            if m:
                tool_calls.append({"name": "close_app", "args": {"process_name": m.group(1)}})

        if "focus" in text:
            m = re.search(r"focus (.+)", text)
            if m:
                tool_calls.append({"name": "focus_window", "args": {"window_name": m.group(1)}})

        if "type" in text:
            m = re.search(r"type (.+)", text)
            if m:
                tool_calls.append({"name": "type_text", "args": {"text": m.group(1)}})

        if "timer" in text:
            m = re.search(r"(\d+)\s*minute", text)
            if m:
                tool_calls.append({"name": "start_timer", "args": {"minutes": int(m.group(1))}})

        if "open url" in text or "open website" in text:
            m = re.search(r"(https?://\\S+)", user_text)
            if m:
                tool_calls.append({"name": "open_url", "args": {"url": m.group(1)}})

        assistant_text = "Boss, how can I help?"
        if tool_calls:
            assistant_text = "Boss, got it. Executing your request."

        if "studying" in text or "study" in text:
            assistant_text = "Boss, got it. Let me check your active app."
            tool_calls.insert(0, {"name": "detect_active_app", "args": {"reason": "study_claim"}})

        return LLMResponse(assistant_text=assistant_text, tool_calls=tool_calls)


class LlamaCppLLMProvider(LLMProvider):
    """Offline LLM via llama-cpp-python (optional dependency)."""

    def __init__(self, config: LLMConfig) -> None:
        try:
            llama_cpp = import_module("llama_cpp")
        except Exception as exc:
            raise RuntimeError(
                "llama-cpp-python is not installed. "
                "Run: uv pip install sentra[llm]"
            ) from exc

        if not config.llama_cpp_model_path:
            raise RuntimeError("Local model path not set. Set it in the Sentra CLI: Configure LLM.")

        Llama = getattr(llama_cpp, "Llama")
        self._llm = Llama(model_path=config.llama_cpp_model_path)
        self._max_tokens = config.max_tokens

    def generate(self, user_text: str) -> LLMResponse:
        system = (
            "You are a desktop assistant that calls the user 'Boss'. "
            "Return JSON only with keys: assistant_text, tool_calls."
        )
        prompt = f"{system}\nUser: {user_text}\nAssistant (JSON):"
        output = self._llm(prompt, max_tokens=self._max_tokens, stop=["\n\n"])
        raw = output["choices"][0]["text"].strip()

        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            return LLMResponse(
                assistant_text="Boss, I had trouble parsing that. Try again.",
                tool_calls=[],
            )

        return LLMResponse(
            assistant_text=payload.get("assistant_text", "Boss, ready."),
            tool_calls=payload.get("tool_calls", []),
        )
