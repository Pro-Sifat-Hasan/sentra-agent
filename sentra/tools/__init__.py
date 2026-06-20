"""Sentra tool library — desktop automation, system control, and camera awareness."""

from sentra.tools.apps import (
    close_app,
    confirm_close_app,
    detect_active_app,
    focus_window,
    list_running_apps,
    open_app,
    resolve_app_name_from_process,
    window_action,
)
from sentra.tools.base import ToolFn, ToolRegistry, ToolResult
from sentra.tools.camera import CameraAnalyzer, CameraPresence
from sentra.tools.files import list_directory, read_file, write_file
from sentra.tools.keyboard import delete_selection, key_combo, press_key, replace_text, select_all, type_text
from sentra.tools.mouse import click_mouse, move_mouse, scroll_mouse
from sentra.tools.registry import build_tool_registry
from sentra.tools.screen import capture_screen, detect_screen_category, list_monitors
from sentra.tools.system import (
    detect_camera_presence_mood,
    get_clipboard,
    get_datetime,
    media_control,
    run_command,
    set_clipboard,
    set_volume,
    start_timer,
    wait,
)
from sentra.tools.web import open_path, open_url, search_web

__all__ = [
    # base
    "ToolResult",
    "ToolFn",
    "ToolRegistry",
    "build_tool_registry",
    # apps
    "open_app",
    "close_app",
    "confirm_close_app",
    "focus_window",
    "detect_active_app",
    "list_running_apps",
    "resolve_app_name_from_process",
    "window_action",
    # camera
    "CameraAnalyzer",
    "CameraPresence",
    # files
    "read_file",
    "write_file",
    "list_directory",
    # keyboard
    "type_text",
    "key_combo",
    "press_key",
    "select_all",
    "delete_selection",
    "replace_text",
    # mouse
    "move_mouse",
    "click_mouse",
    "scroll_mouse",
    # screen
    "list_monitors",
    "capture_screen",
    "detect_screen_category",
    # system
    "start_timer",
    "detect_camera_presence_mood",
    "get_datetime",
    "wait",
    "get_clipboard",
    "set_clipboard",
    "media_control",
    "set_volume",
    "run_command",
    # web
    "open_url",
    "open_path",
    "search_web",
]
