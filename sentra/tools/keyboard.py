from __future__ import annotations

from typing import Any, Dict, List, cast

from sentra.tools.apps import focus_window
from sentra.tools.base import ToolResult


def type_text(args: Dict[str, Any]) -> ToolResult:
    text = args.get("text")
    if not text:
        return ToolResult(False, "No text provided.")

    window_name = args.get("window_name")
    if window_name:
        focus_window({"window_name": window_name})

    try:
        import pyautogui
        pyautogui.write(str(text))
        return ToolResult(True, "Typed text.")
    except Exception:
        try:
            import keyboard
            keyboard.write(str(text))
            return ToolResult(True, "Typed text.")
        except Exception as exc:
            return ToolResult(False, f"Failed to type text: {exc}")


def key_combo(args: Dict[str, Any]) -> ToolResult:
    raw_keys = args.get("keys")
    if not isinstance(raw_keys, list) or not raw_keys:
        return ToolResult(False, "Keys must be a non-empty list.")
    keys: List[str] = [str(k) for k in cast(list[object], raw_keys)]
    try:
        import pyautogui
        pyautogui.hotkey(*keys)
        return ToolResult(True, "Hotkey sent.", data={"keys": keys})
    except Exception as exc:
        return ToolResult(False, f"Failed to send hotkey: {exc}")


def press_key(args: Dict[str, Any]) -> ToolResult:
    try:
        import pyautogui

        key = args.get("key")
        if not key:
            return ToolResult(False, "No key provided.")
        presses = int(args.get("presses", 1))
        interval = float(args.get("interval", 0))
        window_name = args.get("window_name")
        if window_name:
            focus_window({"window_name": window_name})
        pyautogui.press(str(key), presses=presses, interval=interval)
        return ToolResult(True, "Key pressed.", data={"key": key, "presses": presses})
    except Exception as exc:
        return ToolResult(False, f"Failed to press key: {exc}")


def select_all(_: Dict[str, Any]) -> ToolResult:
    return key_combo({"keys": ["ctrl", "a"]})


def delete_selection(_: Dict[str, Any]) -> ToolResult:
    return key_combo({"keys": ["backspace"]})


def replace_text(args: Dict[str, Any]) -> ToolResult:
    text = args.get("text")
    if text is None:
        return ToolResult(False, "No text provided.")
    select_all({})
    return type_text({"text": text})
