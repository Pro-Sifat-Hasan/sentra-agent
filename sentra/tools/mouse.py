from __future__ import annotations

from typing import Any, Dict

from sentra.tools.apps import focus_window
from sentra.tools.base import ToolResult


def move_mouse(args: Dict[str, Any]) -> ToolResult:
    try:
        import pyautogui

        x = int(args.get("x", 0))
        y = int(args.get("y", 0))
        duration = float(args.get("duration", 0))
        relative = bool(args.get("relative", False))
        if relative:
            pyautogui.moveRel(x, y, duration=duration)
        else:
            pyautogui.moveTo(x, y, duration=duration)
        return ToolResult(True, "Mouse moved.", data={"x": x, "y": y})
    except Exception as exc:
        return ToolResult(False, f"Failed to move mouse: {exc}")


def click_mouse(args: Dict[str, Any]) -> ToolResult:
    try:
        import pyautogui

        window_name = args.get("window_name")
        if window_name:
            focus_window({"window_name": window_name})

        button = (args.get("button") or "left").lower()
        clicks = int(args.get("clicks", 1))
        interval = float(args.get("interval", 0))
        x = args.get("x")
        y = args.get("y")
        if x is not None and y is not None:
            pyautogui.click(x=int(x), y=int(y), button=button, clicks=clicks, interval=interval)
        else:
            pyautogui.click(button=button, clicks=clicks, interval=interval)
        return ToolResult(True, "Mouse clicked.", data={"button": button, "clicks": clicks})
    except Exception as exc:
        return ToolResult(False, f"Failed to click mouse: {exc}")


def scroll_mouse(args: Dict[str, Any]) -> ToolResult:
    try:
        import pyautogui

        window_name = args.get("window_name")
        if window_name:
            focus_window({"window_name": window_name})

        amount = int(args.get("amount", 0))
        x = args.get("x")
        y = args.get("y")
        axis = (args.get("axis") or "vertical").lower()
        if axis == "horizontal" and hasattr(pyautogui, "hscroll"):
            pyautogui.hscroll(amount, x=int(x) if x is not None else None, y=int(y) if y is not None else None)
        else:
            pyautogui.scroll(amount, x=int(x) if x is not None else None, y=int(y) if y is not None else None)
        return ToolResult(True, "Mouse scrolled.", data={"amount": amount, "axis": axis})
    except Exception as exc:
        return ToolResult(False, f"Failed to scroll mouse: {exc}")
