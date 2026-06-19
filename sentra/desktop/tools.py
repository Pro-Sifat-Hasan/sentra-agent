from __future__ import annotations

import ctypes
import os
import subprocess
import threading
import time
import webbrowser
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, cast

from urllib.parse import quote_plus

import psutil

# Optional UI automation libraries – disable PyAutoGUI fail‑safe to allow moves to (0,0)
try:
    import pyautogui

    cast(Any, pyautogui).FAILSAFE = False
except Exception:
    # pyautogui may be unavailable in some minimal environments; individual functions handle ImportError.
    pass

from sentra.core.config import Config


@dataclass
class ToolResult:
    ok: bool
    message: str
    data: Optional[Dict[str, Any]] = None
    requires_confirmation: bool = False


ToolFn = Callable[[Dict[str, Any]], ToolResult]

DEFAULT_APP_ALIASES = {
    "google chrome": "chrome",
    "chrome.exe": "chrome",
    "microsoft edge": "edge",
    "msedge.exe": "edge",
    "brave.exe": "brave",
    "firefox.exe": "firefox",
    "vs code": "vscode",
    "visual studio code": "vscode",
    "code": "vscode",
    "code.exe": "vscode",
    "notepad.exe": "notepad",
}


class ToolRegistry:
    """Registry Pattern — maps tool names to callables at runtime.

    Supports both explicit registration and decorator-style registration::

        registry = ToolRegistry()

        @registry.tool("my_tool")
        def my_tool(args: Dict[str, Any]) -> ToolResult:
            ...
    """

    def __init__(self) -> None:
        self._tools: Dict[str, ToolFn] = {}

    def register(self, name: str, fn: ToolFn) -> None:
        self._tools[name] = fn

    def tool(self, name: str) -> Callable[[ToolFn], ToolFn]:
        """Decorator that registers a function under *name*."""
        def decorator(fn: ToolFn) -> ToolFn:
            self.register(name, fn)
            return fn
        return decorator

    def get(self, name: str) -> ToolFn:
        if name not in self._tools:
            raise KeyError(f"Tool not found: {name!r}. Available: {self.list()}")
        return self._tools[name]

    def list(self) -> List[str]:
        return sorted(self._tools.keys())

    def __contains__(self, name: str) -> bool:
        return name in self._tools


def build_tool_registry(config: Config) -> ToolRegistry:
    registry = ToolRegistry()

    registry.register("open_app", lambda args: open_app(config, args))
    registry.register("focus_window", focus_window)
    registry.register("close_app", close_app)
    registry.register("type_text", type_text)
    registry.register("open_url", open_url)
    registry.register("search_web", search_web)
    registry.register("start_timer", start_timer)
    registry.register("detect_active_app", detect_active_app)
    registry.register("list_running_apps", list_running_apps)
    registry.register("detect_screen_category", detect_screen_category)
    registry.register("detect_camera_presence_mood", detect_camera_presence_mood)
    registry.register("move_mouse", move_mouse)
    registry.register("click_mouse", click_mouse)
    registry.register("scroll_mouse", scroll_mouse)
    registry.register("key_combo", key_combo)
    registry.register("select_all", select_all)
    registry.register("delete_selection", delete_selection)
    registry.register("replace_text", replace_text)
    registry.register("open_path", open_path)
    registry.register("list_monitors", list_monitors)
    registry.register("capture_screen", capture_screen)

    return registry


def _normalize_app_key(name: str) -> str:
    cleaned = (name or "").strip().lower()
    if cleaned.endswith(".exe"):
        cleaned = cleaned[:-4]
    return cleaned


def _resolve_app_key(config: Config, app_name: str) -> Optional[str]:
    raw = (app_name or "").strip().lower()
    if not raw:
        return None
    cleaned = _normalize_app_key(raw)
    if cleaned in config.apps.open_app:
        return cleaned
    if raw in config.apps.open_app:
        return raw
    if cleaned in config.apps.aliases:
        return config.apps.aliases[cleaned]
    if raw in config.apps.aliases:
        return config.apps.aliases[raw]
    if raw in DEFAULT_APP_ALIASES:
        return DEFAULT_APP_ALIASES[raw]
    if cleaned in DEFAULT_APP_ALIASES:
        return DEFAULT_APP_ALIASES[cleaned]
    return None


def resolve_app_name_from_process(config: Config, process_name: str) -> Optional[str]:
    cleaned = _normalize_app_key(process_name)
    if cleaned in config.apps.open_app:
        return cleaned
    if cleaned in config.apps.aliases:
        return config.apps.aliases[cleaned]
    if cleaned in DEFAULT_APP_ALIASES:
        return DEFAULT_APP_ALIASES[cleaned]
    return None


def open_app(config: Config, args: Dict[str, Any]) -> ToolResult:
    app_name = (args.get("app_name") or "").strip()
    if not app_name:
        return ToolResult(False, "No app name provided.")

    resolved = _resolve_app_key(config, app_name)
    if not resolved:
        return ToolResult(
            False,
            f"No app mapping found for '{app_name}'. Configure it in config.yaml.",
        )

    mapping = config.apps.open_app.get(resolved)
    if not mapping:
        return ToolResult(
            False,
            f"No app mapping found for '{app_name}'. Configure it in config.yaml.",
        )

    command = mapping.get("command")
    if not command:
        return ToolResult(False, f"Missing command for '{app_name}'.")

    # Retrieve command-line arguments list; ensure it's a list of strings.
    raw_args = mapping.get("args")
    if raw_args is None:
        args_list: List[str] = []
    else:
        # Cast each argument to string for safety.
        args_list = [str(item) for item in raw_args]
    try:
        subprocess.Popen([command, *args_list], shell=False)
    except Exception as exc:  # noqa: BLE001
        return ToolResult(False, f"Failed to open '{resolved}': {exc}")

    return ToolResult(True, f"Opened {resolved}.", data={"app_name": resolved})


def _normalize_process_name(process_name: str) -> str:
    cleaned = (process_name or "").strip().lower()
    if cleaned.endswith(".exe"):
        return cleaned
    return f"{cleaned}.exe"


def close_app(args: Dict[str, Any]) -> ToolResult:
    raw_name = (args.get("process_name") or "").strip().lower()
    process_name = _normalize_process_name(raw_name)
    if not process_name:
        return ToolResult(False, "No process name provided.")

    matching: List[psutil.Process] = []
    for proc in psutil.process_iter(["name"]):
        name = (proc.info.get("name") or "").lower()
        if name == process_name or name == raw_name:
            matching.append(proc)

    if not matching:
        return ToolResult(False, f"No running process named '{raw_name}'.")

    return ToolResult(
        True,
        f"Ready to close {raw_name}.",
        data={"count": len(matching), "process_name": raw_name},
        requires_confirmation=True,
    )


def _terminate_processes(process_name: str) -> ToolResult:
    normalized = _normalize_process_name(process_name)
    terminated = 0
    for proc in psutil.process_iter(["name"]):
        name = (proc.info.get("name") or "").lower()
        if name == normalized or name == process_name:
            try:
                proc.terminate()
                terminated += 1
            except Exception:  # noqa: BLE001
                continue

    if terminated == 0:
        return ToolResult(False, f"Failed to close '{process_name}'.")

    return ToolResult(True, f"Closed {process_name}.", data={"terminated": terminated})


def focus_window(args: Dict[str, Any]) -> ToolResult:
    target = (args.get("window_name") or "").strip().lower()
    if not target:
        return ToolResult(False, "No window name provided.")

    user32 = ctypes.windll.user32
    handles: List[int] = []

    def enum_handler(hwnd: int, _: int) -> bool:
        if user32.IsWindowVisible(hwnd):
            length = user32.GetWindowTextLengthW(hwnd)
            if length > 0:
                buffer = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buffer, length + 1)
                title = buffer.value.lower()
                if target in title:
                    handles.append(int(hwnd))
        return True

    enum_proc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_int, ctypes.c_int)(enum_handler)
    user32.EnumWindows(enum_proc, 0)

    if not handles:
        return ToolResult(False, f"No window matching '{target}'.")

    user32.SetForegroundWindow(handles[0])
    return ToolResult(True, f"Focused window with '{target}'.")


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
    except Exception:  # noqa: BLE001
        try:
            import keyboard

            keyboard.write(str(text))
            return ToolResult(True, "Typed text.")
        except Exception as exc:  # noqa: BLE001
            return ToolResult(False, f"Failed to type text: {exc}")


def open_url(args: Dict[str, Any]) -> ToolResult:
    url = (args.get("url") or "").strip()
    if not url:
        return ToolResult(False, "No URL provided.")

    webbrowser.open(url)
    return ToolResult(True, f"Opened URL.")


def open_path(args: Dict[str, Any]) -> ToolResult:
    path = (args.get("path") or "").strip()
    if not path:
        return ToolResult(False, "No path provided.")
    try:
        os.startfile(path)
        return ToolResult(True, "Opened path.", data={"path": path})
    except Exception as exc:  # noqa: BLE001
        return ToolResult(False, f"Failed to open path: {exc}")


def search_web(args: Dict[str, Any]) -> ToolResult:
    query = (args.get("query") or "").strip()
    if not query:
        return ToolResult(False, "No search query provided.")

    url = f"https://www.google.com/search?q={quote_plus(query)}"
    webbrowser.open(url)
    return ToolResult(True, "Opened web search.", data={"url": url})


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
    except Exception as exc:  # noqa: BLE001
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
    except Exception as exc:  # noqa: BLE001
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
    except Exception as exc:  # noqa: BLE001
        return ToolResult(False, f"Failed to scroll mouse: {exc}")


def key_combo(args: Dict[str, Any]) -> ToolResult:
    raw_keys = args.get("keys")
    if not isinstance(raw_keys, list) or not raw_keys:
        return ToolResult(False, "Keys must be a non-empty list.")
    keys: List[str] = [str(key) for key in cast(list[object], raw_keys)]
    try:
        import pyautogui

        pyautogui.hotkey(*keys)
        return ToolResult(True, "Hotkey sent.", data={"keys": keys})
    except Exception as exc:  # noqa: BLE001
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
    except Exception as exc:  # noqa: BLE001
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

def start_timer(args: Dict[str, Any]) -> ToolResult:
    minutes_raw = args.get("minutes")
    if minutes_raw is None:
        return ToolResult(False, "Minutes not provided.")
    try:
        minutes = int(minutes_raw)
    except Exception:  # noqa: BLE001
        return ToolResult(False, "Minutes must be an integer.")

    def _timer():
        time.sleep(minutes * 60)

    threading.Thread(target=_timer, daemon=True).start()
    return ToolResult(True, f"Started a {minutes}-minute timer.")


def detect_active_app(_: Dict[str, Any]) -> ToolResult:
    user32 = ctypes.windll.user32
    # kernel32 = ctypes.windll.kernel32  # unused, kept for potential future use
    hwnd = user32.GetForegroundWindow()
    if hwnd == 0:
        return ToolResult(False, "No active window detected.")

    length = user32.GetWindowTextLengthW(hwnd)
    buffer = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buffer, length + 1)
    title = buffer.value

    pid = ctypes.c_ulong()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    process_name = ""
    try:
        process = psutil.Process(pid.value)
        process_name = process.name()
    except Exception:  # noqa: BLE001
        process_name = "unknown"

    return ToolResult(
        True,
        "Active app detected.",
        data={
            "process": process_name,
            "window_title": title,
        },
    )


def list_running_apps(_: Dict[str, Any]) -> ToolResult:
    names = sorted({(p.info.get("name") or "").lower() for p in psutil.process_iter(["name"]) if p.info})
    return ToolResult(True, "Running apps listed.", data={"processes": names})


def detect_screen_category(_: Dict[str, Any]) -> ToolResult:
    return ToolResult(
        False,
        "Screen classifier not enabled.",
        data={"category": "unknown"},
    )


def detect_camera_presence_mood(_: Dict[str, Any]) -> ToolResult:
    return ToolResult(
        False,
        "Camera awareness not enabled.",
        data={"present": False, "mood_hint": "unknown"},
    )


def list_monitors(_: Dict[str, Any]) -> ToolResult:
    try:
        import mss
        # Initialize list to collect monitor information
        monitors: List[Dict[str, Any]] = []
        sct: Any = mss.mss()
        for idx, mon in enumerate(sct.monitors):
            monitor_info: Dict[str, Any] = {
                "id": idx,
                "left": mon.get("left"),
                "top": mon.get("top"),
                "width": mon.get("width"),
                "height": mon.get("height"),
                "is_virtual": idx == 0,
                "is_primary": idx == 1,
            }
            monitors.append(monitor_info)
        return ToolResult(True, "Monitors listed.", data={"monitors": monitors})
    except Exception as exc:  # noqa: BLE001
        return ToolResult(False, f"Failed to list monitors: {exc}")


def capture_screen(args: Dict[str, Any]) -> ToolResult:
    try:
        import mss
        from PIL import Image

        monitor_id = int(args.get("monitor", 1))
        region = args.get("region")
        max_width = args.get("max_width")
        max_height = args.get("max_height")

        # Use Any for the mss screen capture object to avoid type‑checking issues
        sct: Any = mss.mss()
        if region:
            target = {
                "left": int(region.get("left", 0)),
                "top": int(region.get("top", 0)),
                "width": int(region.get("width", 0)),
                "height": int(region.get("height", 0)),
            }
        else:
            target = sct.monitors[monitor_id]

        shot: Any = sct.grab(target)
        # Image.frombytes expects bytes; the type of shot.rgb is opaque, so ignore type check
        image = Image.frombytes("RGB", shot.size, shot.rgb)

        width, height = image.size
        if max_width or max_height:
            target_w = int(max_width or width)
            target_h = int(max_height or height)
            scale = min(target_w / width, target_h / height, 1.0)
            if scale < 1.0:
                new_size = (max(1, int(width * scale)), max(1, int(height * scale)))
                image = image.resize(new_size)
                width, height = image.size

        return ToolResult(
            True,
            "Captured screen.",
            data={
                "format": "RGB",
                "size": (width, height),
                "monitor": monitor_id,
                "image": image.tobytes(),
            },
        )
    except Exception as exc:  # noqa: BLE001
        return ToolResult(False, f"Failed to capture screen: {exc}")




def confirm_close_app(args: Dict[str, Any]) -> ToolResult:
    process_name = (args.get("process_name") or "").strip().lower()
    if not process_name:
        return ToolResult(False, "No process name provided.")
    return _terminate_processes(process_name)
