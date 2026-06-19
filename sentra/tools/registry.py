from __future__ import annotations

from sentra.core.config import Config
from sentra.tools.apps import (
    close_app,
    detect_active_app,
    focus_window,
    list_running_apps,
    open_app,
)
from sentra.tools.base import ToolRegistry
from sentra.tools.keyboard import delete_selection, key_combo, press_key, replace_text, select_all, type_text
from sentra.tools.mouse import click_mouse, move_mouse, scroll_mouse
from sentra.tools.screen import capture_screen, detect_screen_category, list_monitors
from sentra.tools.system import detect_camera_presence_mood, start_timer
from sentra.tools.web import open_path, open_url, search_web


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
    registry.register("press_key", press_key)

    return registry
