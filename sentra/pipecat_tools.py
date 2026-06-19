from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional

from pipecat.services.llm_service import FunctionCallParams

from sentra.audit import AuditEvent, AuditLogger
from sentra.camera import CameraAnalyzer
from sentra.config import Config
from sentra.permissions import PermissionManager
from sentra.state import RuntimeState
from sentra.tools import (
    ToolResult,
    close_app,
    confirm_close_app,
    detect_active_app,
    detect_camera_presence_mood,
    focus_window,
    list_monitors,
    list_running_apps,
    move_mouse,
    click_mouse,
    scroll_mouse,
    key_combo,
    press_key,
    select_all,
    delete_selection,
    replace_text,
    open_app,
    open_url,
    resolve_app_name_from_process,
    search_web,
    start_timer,
    open_path,
    type_text,
    capture_screen,
)


@dataclass
class ToolContext:
    config: Config
    audit: AuditLogger
    permissions: PermissionManager
    state: RuntimeState
    camera: Optional[CameraAnalyzer]


def _to_payload(result: ToolResult, extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    payload = {
        "ok": result.ok,
        "message": result.message,
        "data": result.data,
    }
    if extra:
        payload.update(extra)
    return payload


def _log_tool(audit: AuditLogger, name: str, result: ToolResult, extra: Optional[Dict[str, Any]] = None) -> None:
    data = {
        "tool": name,
        "ok": result.ok,
        "message": result.message,
        "data": result.data,
    }
    if extra:
        data.update(extra)
    audit.log(AuditEvent(event_type="tool_result", message=f"Tool {name} executed.", data=data))


async def tool_open_app(params: FunctionCallParams, ctx: ToolContext) -> None:
    app_name = params.arguments.get("app_name", "")
    result = open_app(ctx.config, {"app_name": app_name})
    _log_tool(ctx.audit, "open_app", result)
    await params.result_callback(_to_payload(result))


async def tool_focus_window(params: FunctionCallParams, ctx: ToolContext) -> None:
    window_name = params.arguments.get("window_name", "")
    result = focus_window({"window_name": window_name})
    _log_tool(ctx.audit, "focus_window", result)
    await params.result_callback(_to_payload(result))


async def tool_close_app(params: FunctionCallParams, ctx: ToolContext) -> None:
    process_name = params.arguments.get("process_name", "")
    if ctx.permissions.requires_confirmation("close_app"):
        pending = ctx.permissions.create_pending("close_app", {"process_name": process_name})
        result = ToolResult(
            True,
            f"Confirmation required to close {process_name}.",
            data={"action_id": pending.action_id, "process_name": process_name},
            requires_confirmation=True,
        )
        _log_tool(ctx.audit, "close_app", result, {"requires_confirmation": True})
        await params.result_callback(_to_payload(result, {"requires_confirmation": True}))
        return

    result = confirm_close_app({"process_name": process_name})
    _log_tool(ctx.audit, "close_app", result)
    await params.result_callback(_to_payload(result))


async def tool_confirm_action(params: FunctionCallParams, ctx: ToolContext) -> None:
    action_id = params.arguments.get("action_id", "")
    pending = ctx.permissions.consume(action_id)
    if not pending:
        result = ToolResult(False, "No pending action found.")
        _log_tool(ctx.audit, "confirm_action", result)
        await params.result_callback(_to_payload(result))
        return

    if pending.tool_name == "close_app":
        result = confirm_close_app(pending.args)
        _log_tool(ctx.audit, "confirm_action", result, {"action_id": action_id})
        await params.result_callback(_to_payload(result))
        return

    result = ToolResult(False, f"Unsupported pending action: {pending.tool_name}")
    _log_tool(ctx.audit, "confirm_action", result, {"action_id": action_id})
    await params.result_callback(_to_payload(result))


async def tool_type_text(params: FunctionCallParams, ctx: ToolContext) -> None:
    text = params.arguments.get("text", "")
    window_name = params.arguments.get("window_name")
    result = type_text({"text": text, "window_name": window_name})
    _log_tool(ctx.audit, "type_text", result)
    await params.result_callback(_to_payload(result))


async def tool_open_url(params: FunctionCallParams, ctx: ToolContext) -> None:
    url = params.arguments.get("url", "")
    result = open_url({"url": url})
    _log_tool(ctx.audit, "open_url", result)
    await params.result_callback(_to_payload(result))


async def tool_search_web(params: FunctionCallParams, ctx: ToolContext) -> None:
    query = params.arguments.get("query", "")
    result = search_web({"query": query})
    _log_tool(ctx.audit, "search_web", result)
    await params.result_callback(_to_payload(result))


async def tool_start_timer(params: FunctionCallParams, ctx: ToolContext) -> None:
    minutes = params.arguments.get("minutes", 0)
    result = start_timer({"minutes": minutes})
    _log_tool(ctx.audit, "start_timer", result)
    await params.result_callback(_to_payload(result))


async def tool_open_path(params: FunctionCallParams, ctx: ToolContext) -> None:
    path = params.arguments.get("path", "")
    result = open_path({"path": path})
    _log_tool(ctx.audit, "open_path", result)
    await params.result_callback(_to_payload(result))

async def tool_list_monitors(params: FunctionCallParams, ctx: ToolContext) -> None:
    if not ctx.config.privacy.screen_awareness_enabled or not ctx.config.screen.enabled:
        result = ToolResult(False, "Screen capture is disabled.")
        _log_tool(ctx.audit, "list_monitors", result)
        await params.result_callback(_to_payload(result))
        return

    result = list_monitors({})
    _log_tool(ctx.audit, "list_monitors", result)
    await params.result_callback(_to_payload(result))


async def tool_capture_screen(params: FunctionCallParams, ctx: ToolContext) -> None:
    if not ctx.config.privacy.screen_awareness_enabled or not ctx.config.screen.enabled:
        result = ToolResult(False, "Screen capture is disabled.")
        _log_tool(ctx.audit, "capture_screen", result)
        await params.result_callback(_to_payload(result))
        return

    args = dict(params.arguments)
    args.setdefault("monitor", ctx.config.screen.default_monitor)
    args.setdefault("max_width", ctx.config.screen.max_width)
    args.setdefault("max_height", ctx.config.screen.max_height)
    result = capture_screen(args)
    if not result.ok or not result.data:
        _log_tool(ctx.audit, "capture_screen", result)
        await params.result_callback(_to_payload(result))
        return

    image_bytes = result.data.pop("image", None)
    size = result.data.pop("size", None)
    fmt = result.data.pop("format", "RGB")
    monitor_id = result.data.get("monitor")
    if image_bytes and size:
        await params.context.add_image_frame_message(
            format=fmt,
            size=tuple(size),
            image=image_bytes,
            text=f"Screen capture (monitor {monitor_id}).",
        )

    _log_tool(ctx.audit, "capture_screen", result)
    await params.result_callback(_to_payload(result))


async def tool_move_mouse(params: FunctionCallParams, ctx: ToolContext) -> None:
    result = move_mouse(params.arguments)
    _log_tool(ctx.audit, "move_mouse", result)
    await params.result_callback(_to_payload(result))


async def tool_click_mouse(params: FunctionCallParams, ctx: ToolContext) -> None:
    result = click_mouse(params.arguments)
    _log_tool(ctx.audit, "click_mouse", result)
    await params.result_callback(_to_payload(result))


async def tool_scroll_mouse(params: FunctionCallParams, ctx: ToolContext) -> None:
    result = scroll_mouse(params.arguments)
    _log_tool(ctx.audit, "scroll_mouse", result)
    await params.result_callback(_to_payload(result))


async def tool_key_combo(params: FunctionCallParams, ctx: ToolContext) -> None:
    result = key_combo(params.arguments)
    _log_tool(ctx.audit, "key_combo", result)
    await params.result_callback(_to_payload(result))


async def tool_press_key(params: FunctionCallParams, ctx: ToolContext) -> None:
    result = press_key(params.arguments)
    _log_tool(ctx.audit, "press_key", result)
    await params.result_callback(_to_payload(result))


async def tool_select_all(params: FunctionCallParams, ctx: ToolContext) -> None:
    result = select_all({})
    _log_tool(ctx.audit, "select_all", result)
    await params.result_callback(_to_payload(result))


async def tool_delete_selection(params: FunctionCallParams, ctx: ToolContext) -> None:
    result = delete_selection({})
    _log_tool(ctx.audit, "delete_selection", result)
    await params.result_callback(_to_payload(result))


async def tool_replace_text(params: FunctionCallParams, ctx: ToolContext) -> None:
    text = params.arguments.get("text", "")
    result = replace_text({"text": text})
    _log_tool(ctx.audit, "replace_text", result)
    await params.result_callback(_to_payload(result))

async def tool_list_running_apps(params: FunctionCallParams, ctx: ToolContext) -> None:
    result = list_running_apps({})
    _log_tool(ctx.audit, "list_running_apps", result)
    await params.result_callback(_to_payload(result))


async def tool_detect_active_app(params: FunctionCallParams, ctx: ToolContext) -> None:
    if not ctx.config.privacy.screen_awareness_enabled:
        result = ToolResult(False, "Screen awareness is disabled.")
        _log_tool(ctx.audit, "detect_active_app", result)
        await params.result_callback(_to_payload(result))
        return

    result = detect_active_app({})
    extra: Dict[str, Any] = {}
    if result.ok and result.data:
        app_name = resolve_app_name_from_process(ctx.config, result.data.get("process", ""))
        if app_name:
            result.data["app_name"] = app_name

    if result.ok and result.data and ctx.config.social.enabled:
        text = f"{result.data.get('process', '')} {result.data.get('window_title', '')}"
        keyword = ctx.state.social_tracker.match_reels(text)
        if keyword:
            ctx.state.social_tracker.record(keyword)
            extra["reels_source"] = keyword
            if ctx.state.social_tracker.should_nudge():
                extra["social_nudge"] = (
                    "Boss, I've noticed you've been watching a lot of reels lately. "
                    "Want me to switch you to study mode or set a focus timer?"
                )
                ctx.state.social_tracker.mark_nudged()

    _log_tool(ctx.audit, "detect_active_app", result, extra)
    await params.result_callback(_to_payload(result, extra))


async def tool_detect_camera_presence_mood(params: FunctionCallParams, ctx: ToolContext) -> None:
    if not ctx.config.privacy.camera_awareness_enabled or not ctx.config.camera.enabled:
        result = ToolResult(False, "Camera awareness is disabled.")
        _log_tool(ctx.audit, "detect_camera_presence_mood", result)
        await params.result_callback(_to_payload(result))
        return

    if not ctx.camera:
        result = ToolResult(False, "Camera analyzer not available.")
        _log_tool(ctx.audit, "detect_camera_presence_mood", result)
        await params.result_callback(_to_payload(result))
        return

    presence = ctx.camera.analyze()
    result = ToolResult(
        True,
        "Camera presence analyzed.",
        data={
            "present": presence.present,
            "mood_hint": presence.mood_hint,
            "details": presence.details,
        },
    )
    _log_tool(ctx.audit, "detect_camera_presence_mood", result)
    await params.result_callback(_to_payload(result))


async def tool_set_mode(params: FunctionCallParams, ctx: ToolContext) -> None:
    mode = params.arguments.get("mode", "normal")
    ctx.state.mode = mode
    result = ToolResult(True, f"Mode set to {mode}.")
    _log_tool(ctx.audit, "set_mode", result)
    await params.result_callback(_to_payload(result))
