from __future__ import annotations

import ctypes
import subprocess
from typing import Any, Dict, List, Optional

import psutil

from sentra.core.config import Config
from sentra.tools.base import ToolResult


DEFAULT_APP_ALIASES: Dict[str, str] = {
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
        return ToolResult(False, f"No app mapping found for '{app_name}'. Add it via the Sentra CLI settings.")

    mapping = config.apps.open_app.get(resolved)
    if not mapping:
        return ToolResult(False, f"No app mapping found for '{app_name}'. Add it via the Sentra CLI settings.")

    command = mapping.get("command")
    if not command:
        return ToolResult(False, f"Missing command for '{app_name}'.")

    raw_args = mapping.get("args")
    args_list: List[str] = [] if raw_args is None else [str(item) for item in raw_args]
    try:
        subprocess.Popen([command, *args_list], shell=False)
    except Exception as exc:
        return ToolResult(False, f"Failed to open '{resolved}': {exc}")

    return ToolResult(True, f"Opened {resolved}.", data={"app_name": resolved})


def _normalize_process_name(process_name: str) -> str:
    cleaned = (process_name or "").strip().lower()
    return cleaned if cleaned.endswith(".exe") else f"{cleaned}.exe"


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
            except Exception:
                continue

    if terminated == 0:
        return ToolResult(False, f"Failed to close '{process_name}'.")

    return ToolResult(True, f"Closed {process_name}.", data={"terminated": terminated})


def confirm_close_app(args: Dict[str, Any]) -> ToolResult:
    process_name = (args.get("process_name") or "").strip().lower()
    if not process_name:
        return ToolResult(False, "No process name provided.")
    return _terminate_processes(process_name)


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
                if target in buffer.value.lower():
                    handles.append(int(hwnd))
        return True

    enum_proc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_int, ctypes.c_int)(enum_handler)
    user32.EnumWindows(enum_proc, 0)

    if not handles:
        return ToolResult(False, f"No window matching '{target}'.")

    user32.SetForegroundWindow(handles[0])
    return ToolResult(True, f"Focused window with '{target}'.")


# ShowWindow commands: minimize / maximize / restore.
_SHOW_WINDOW_CMDS: Dict[str, int] = {"minimize": 6, "maximize": 3, "restore": 9}


def window_action(args: Dict[str, Any]) -> ToolResult:
    """Minimize, maximize, or restore a window (the active one by default)."""
    action = (args.get("action") or "").strip().lower()
    cmd = _SHOW_WINDOW_CMDS.get(action)
    if cmd is None:
        return ToolResult(False, "Action must be 'minimize', 'maximize', or 'restore'.")

    user32 = ctypes.windll.user32
    target = (args.get("window_name") or "").strip().lower()
    hwnd = 0

    if target:
        handles: List[int] = []

        def enum_handler(handle: int, _: int) -> bool:
            if user32.IsWindowVisible(handle):
                length = user32.GetWindowTextLengthW(handle)
                if length > 0:
                    buffer = ctypes.create_unicode_buffer(length + 1)
                    user32.GetWindowTextW(handle, buffer, length + 1)
                    if target in buffer.value.lower():
                        handles.append(int(handle))
            return True

        enum_proc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_int, ctypes.c_int)(enum_handler)
        user32.EnumWindows(enum_proc, 0)
        if not handles:
            return ToolResult(False, f"No window matching '{target}'.")
        hwnd = handles[0]
    else:
        hwnd = user32.GetForegroundWindow()
        if hwnd == 0:
            return ToolResult(False, "No active window detected.")

    user32.ShowWindow(hwnd, cmd)
    return ToolResult(True, f"Window {action} done.", data={"action": action})


def detect_active_app(_: Dict[str, Any]) -> ToolResult:
    user32 = ctypes.windll.user32
    hwnd = user32.GetForegroundWindow()
    if hwnd == 0:
        return ToolResult(False, "No active window detected.")

    length = user32.GetWindowTextLengthW(hwnd)
    buffer = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buffer, length + 1)
    title = buffer.value

    pid = ctypes.c_ulong()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    try:
        process_name = psutil.Process(pid.value).name()
    except Exception:
        process_name = "unknown"

    return ToolResult(True, "Active app detected.", data={"process": process_name, "window_title": title})


def list_running_apps(_: Dict[str, Any]) -> ToolResult:
    names = sorted({(p.info.get("name") or "").lower() for p in psutil.process_iter(["name"]) if p.info})
    return ToolResult(True, "Running apps listed.", data={"processes": names})
