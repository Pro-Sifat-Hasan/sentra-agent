from __future__ import annotations

import datetime as _dt
import subprocess
import threading
import time
from typing import Any, Dict

from sentra.tools.base import ToolResult

# Media / volume virtual keys understood by pyautogui.press().
_MEDIA_KEYS: Dict[str, str] = {
    "playpause": "playpause",
    "play": "playpause",
    "pause": "playpause",
    "next": "nexttrack",
    "previous": "prevtrack",
    "prev": "prevtrack",
    "stop": "stop",
}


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


def get_datetime(_: Dict[str, Any]) -> ToolResult:
    """Return the current local date and time."""
    now = _dt.datetime.now()
    return ToolResult(
        True,
        now.strftime("It is %A, %d %B %Y, %I:%M %p."),
        data={"iso": now.isoformat(timespec="seconds"), "weekday": now.strftime("%A")},
    )


def wait(args: Dict[str, Any]) -> ToolResult:
    """Pause for a bounded number of seconds (useful between UI actions)."""
    try:
        seconds = float(args.get("seconds", 0))
    except Exception:
        return ToolResult(False, "Seconds must be a number.")
    seconds = max(0.0, min(seconds, 30.0))  # never block the pipeline too long
    time.sleep(seconds)
    return ToolResult(True, f"Waited {seconds:g} seconds.", data={"seconds": seconds})


def get_clipboard(_: Dict[str, Any]) -> ToolResult:
    """Read the current text contents of the Windows clipboard."""
    try:
        completed = subprocess.run(
            ["powershell", "-NoProfile", "-Command", "Get-Clipboard -Raw"],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except Exception as exc:
        return ToolResult(False, f"Failed to read clipboard: {exc}")
    text = (completed.stdout or "").rstrip("\r\n")
    return ToolResult(True, "Read clipboard.", data={"text": text})


def set_clipboard(args: Dict[str, Any]) -> ToolResult:
    """Copy text onto the Windows clipboard."""
    text = args.get("text")
    if text is None:
        return ToolResult(False, "No text provided.")
    try:
        subprocess.run(["clip"], input=str(text), text=True, timeout=10, check=True)
    except Exception as exc:
        return ToolResult(False, f"Failed to set clipboard: {exc}")
    return ToolResult(True, "Copied text to clipboard.", data={"length": len(str(text))})


def media_control(args: Dict[str, Any]) -> ToolResult:
    """Control media playback (play/pause/next/previous/stop) via media keys."""
    action = (args.get("action") or "").strip().lower()
    key = _MEDIA_KEYS.get(action)
    if not key:
        return ToolResult(
            False,
            f"Unknown media action '{action}'. Use: play, pause, next, previous, stop.",
        )
    try:
        import pyautogui

        pyautogui.press(key)
    except Exception as exc:
        return ToolResult(False, f"Failed to send media key: {exc}")
    return ToolResult(True, f"Media: {action}.", data={"action": action})


def set_volume(args: Dict[str, Any]) -> ToolResult:
    """Adjust the system volume: up, down, or mute (toggle)."""
    action = (args.get("action") or "").strip().lower()
    if action not in {"up", "down", "mute"}:
        return ToolResult(False, "Volume action must be 'up', 'down', or 'mute'.")
    try:
        import pyautogui

        if action == "mute":
            pyautogui.press("volumemute")
        else:
            steps = max(1, min(int(args.get("steps", 5)), 20))
            key = "volumeup" if action == "up" else "volumedown"
            pyautogui.press(key, presses=steps)
    except Exception as exc:
        return ToolResult(False, f"Failed to change volume: {exc}")
    return ToolResult(True, f"Volume {action}.", data={"action": action})


def run_command(args: Dict[str, Any]) -> ToolResult:
    """Run a shell command and capture its output. Requires confirmation."""
    command = (args.get("command") or "").strip()
    if not command:
        return ToolResult(False, "No command provided.")
    try:
        completed = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=float(args.get("timeout", 30)),
        )
    except subprocess.TimeoutExpired:
        return ToolResult(False, "Command timed out.")
    except Exception as exc:
        return ToolResult(False, f"Failed to run command: {exc}")

    stdout = (completed.stdout or "")[:4000]
    stderr = (completed.stderr or "")[:2000]
    ok = completed.returncode == 0
    return ToolResult(
        ok,
        f"Command exited with code {completed.returncode}.",
        data={"returncode": completed.returncode, "stdout": stdout, "stderr": stderr},
    )
