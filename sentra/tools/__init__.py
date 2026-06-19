"""Sentra tool library — desktop automation, system control, and camera awareness."""

from sentra.tools.apps import (
    close_app,
    confirm_close_app,
    detect_active_app,
    focus_window,
    list_running_apps,
    open_app,
    resolve_app_name_from_process,
)
from sentra.tools.base import ToolFn, ToolRegistry, ToolResult
from sentra.tools.camera import CameraAnalyzer, CameraPresence
from sentra.tools.keyboard import delete_selection, key_combo, press_key, replace_text, select_all, type_text
from sentra.tools.mouse import click_mouse, move_mouse, scroll_mouse
from sentra.tools.registry import build_tool_registry
from sentra.tools.screen import capture_screen, detect_screen_category, list_monitors
from sentra.tools.system import detect_camera_presence_mood, start_timer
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
    # camera
    "CameraAnalyzer",
    "CameraPresence",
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
    # web
    "open_url",
    "open_path",
    "search_web",
]
