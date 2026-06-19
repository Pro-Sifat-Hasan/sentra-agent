from __future__ import annotations

import threading
import time
from typing import Any, Dict

from sentra.tools.base import ToolResult


def start_timer(args: Dict[str, Any]) -> ToolResult:
    minutes_raw = args.get("minutes")
    if minutes_raw is None:
        return ToolResult(False, "Minutes not provided.")
    try:
        minutes = int(minutes_raw)
    except Exception:
        return ToolResult(False, "Minutes must be an integer.")

    def _timer() -> None:
        time.sleep(minutes * 60)

    threading.Thread(target=_timer, daemon=True).start()
    return ToolResult(True, f"Started a {minutes}-minute timer.")


def detect_camera_presence_mood(_: Dict[str, Any]) -> ToolResult:
    return ToolResult(False, "Camera awareness not enabled.", data={"present": False, "mood_hint": "unknown"})
