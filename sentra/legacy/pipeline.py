from __future__ import annotations

import time
from dataclasses import dataclass
from collections.abc import Callable
from typing import Any, Dict, List, Optional

from sentra.core.audit import AuditEvent, AuditLogger
from sentra.core.config import Config
from sentra.desktop.tools import ToolRegistry, ToolResult, confirm_close_app
from sentra.providers.base import LLMProvider as BaseLLM


@dataclass
class PendingConfirmation:
    tool_name: str
    args: Dict[str, Any]
    prompt: str


class AssistantPipeline:
    def __init__(
        self,
        config: Config,
        llm: BaseLLM,
        tools: ToolRegistry,
        audit: AuditLogger,
        speak: Callable[[str], None],
    ) -> None:
        self.config = config
        self.llm = llm
        self.tools = tools
        self.audit = audit
        self.speak = speak
        self.pending_confirmation: Optional[PendingConfirmation] = None

    def handle_user_text(self, user_text: str) -> None:
        if self.pending_confirmation:
            self._handle_confirmation(user_text)
            return

        response = self.llm.generate(user_text)
        self._log_event(
            "llm_response",
            "LLM response generated.",
            {"response": {"assistant_text": response.assistant_text, "tool_calls": response.tool_calls}},
        )
        self.speak(response.assistant_text)
        self._execute_tool_calls(response.tool_calls)

    def _handle_confirmation(self, user_text: str) -> None:
        decision = user_text.lower().strip()
        if decision in {"yes", "y", "confirm", "do it"}:
            pending = self.pending_confirmation
            if pending is None:
                self.speak("Boss, there is nothing pending to confirm.")
                return
            self.pending_confirmation = None
            result = confirm_close_app(pending.args)
            self._log_event("tool_confirmed", "User confirmed action.", {"tool": pending.tool_name})
            self.speak(f"Boss, {result.message}")
            return

        if decision in {"no", "n", "cancel"}:
            self.pending_confirmation = None
            self._log_event("tool_cancelled", "User cancelled action.")
            self.speak("Okay Boss. Want a 25-minute focus timer instead?")
            return

        self.speak("Boss, please say yes or no.")

    def _execute_tool_calls(self, tool_calls: List[Dict[str, Any]]) -> None:
        for tool_call in tool_calls:
            name = tool_call.get("name")
            args = tool_call.get("args") or {}
            if not name:
                continue

            if name == "close_app":
                self._handle_close_app(args)
                continue

            if name in {"detect_active_app", "detect_screen_category", "detect_camera_presence_mood"}:
                if not self._is_tool_enabled(name):
                    self.speak("Boss, that feature is disabled in settings.")
                    continue

            try:
                tool = self.tools.get(name)
            except KeyError:
                self.speak(f"Boss, tool not available: {name}.")
                continue

            started = time.time()
            result = tool(args)
            elapsed_ms = int((time.time() - started) * 1000)
            self._log_tool_result(name, result, elapsed_ms)
            if name == "detect_active_app" and args.get("reason") == "study_claim":
                self._respond_to_study_claim(result)
            else:
                self.speak(f"Boss, {result.message}")

    def _handle_close_app(self, args: Dict[str, Any]) -> None:
        result = self.tools.get("close_app")(args)
        self._log_tool_result("close_app", result, 0)
        if result.requires_confirmation:
            self.pending_confirmation = PendingConfirmation(
                tool_name="close_app",
                args=args,
                prompt=f"Boss, I can close {args.get('process_name')}. Confirm?",
            )
            self.speak(self.pending_confirmation.prompt)
            return

        self.speak(f"Boss, {result.message}")

    def _is_tool_enabled(self, tool_name: str) -> bool:
        if tool_name == "detect_active_app":
            return self.config.privacy.screen_awareness_enabled
        if tool_name == "detect_screen_category":
            return self.config.privacy.screen_awareness_enabled
        if tool_name == "detect_camera_presence_mood":
            return self.config.privacy.camera_awareness_enabled
        return True

    def _log_tool_result(self, name: str, result: ToolResult, elapsed_ms: int) -> None:
        self._log_event(
            "tool_result",
            f"Tool {name} executed.",
            {
                "tool": name,
                "ok": result.ok,
                "message": result.message,
                "data": result.data,
                "elapsed_ms": elapsed_ms,
            },
        )

    def _log_event(self, event_type: str, message: str, data: Optional[Dict[str, Any]] = None) -> None:
        self.audit.log(AuditEvent(event_type=event_type, message=message, data=data))

    def _respond_to_study_claim(self, result: ToolResult) -> None:
        if not result.ok or not result.data:
            self.speak("Boss, I couldn't detect the active app.")
            return

        process = (result.data.get("process") or "").lower()
        title = (result.data.get("window_title") or "").lower()
        descriptor = result.data.get("window_title") or result.data.get("process") or "your current app"

        game_keywords = [
            "valorant",
            "steam",
            "epic games",
            "riot",
            "battle.net",
            "fortnite",
            "cs2",
            "dota",
            "league",
        ]
        looks_like_game = any(word in process or word in title for word in game_keywords)

        if looks_like_game:
            self.speak(
                f"Boss, I can see your active app is {descriptor}. "
                "Want me to close it and open your study materials?"
            )
        else:
            self.speak(
                f"Boss, I can see your active app is {descriptor}. "
                "Want me to open your study materials or start a focus timer?"
            )
