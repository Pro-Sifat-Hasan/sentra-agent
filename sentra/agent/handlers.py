"""Async tool handlers for the Pipecat WebRTC transport.

Design patterns in use:
  - Context Object  : ToolContext carries cross-cutting concerns (audit, permissions,
                      state, camera) so handlers don't receive a dozen parameters.
  - Decorator (via  : _dispatch() wraps every ToolResult with audit logging and the
    _dispatch helper)  result_callback, keeping each handler focused on its own logic.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional

from pipecat.services.llm_service import FunctionCallParams

from sentra.core.audit import AuditEvent, AuditLogger
from sentra.core.config import Config
from sentra.core.permissions import PermissionManager
from sentra.core.state import RuntimeState
from sentra.tools.camera import CameraAnalyzer
from sentra.tools import (
    ToolResult,
    confirm_close_app,
    detect_active_app,
    focus_window,
    get_clipboard,
    get_datetime,
    list_directory,
    list_monitors,
    list_running_apps,
    media_control,
    move_mouse,
    click_mouse,
    read_file,
    run_command,
    scroll_mouse,
    key_combo,
    press_key,
    select_all,
    set_clipboard,
    set_volume,
    delete_selection,
    replace_text,
    open_app,
    open_url,
    resolve_app_name_from_process,
    search_web,
    start_timer,
    open_path,
    type_text,
    wait,
    window_action,
    write_file,
    capture_screen,
)


# ---------------------------------------------------------------------------
# Context Object Pattern
# Carries audit, permissions, state, and camera without parameter drilling.
# ---------------------------------------------------------------------------

@dataclass
class ToolContext:
    config: Config
    audit: AuditLogger
    permissions: PermissionManager
    state: RuntimeState
    camera: Optional[CameraAnalyzer]


# ---------------------------------------------------------------------------
# Decorator Pattern — _dispatch
# Every tool result flows through here: audit log then result_callback.
# Handlers only need to build a ToolResult; _dispatch handles the rest.
# ---------------------------------------------------------------------------

async def _dispatch(
    name: str,
    result: ToolResult,
    params: FunctionCallParams,
    ctx: ToolContext,
    extra: Optional[Dict[str, Any]] = None,
) -> None:
    _log_tool(ctx.audit, name, result, extra)
    await params.result_callback(_to_payload(result, extra))


def _to_payload(result: ToolResult, extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    payload: Dict[str, Any] = {
        "ok": result.ok,
        "message": result.message,
        "data": result.data,
    }
    if extra:
        payload.update(extra)
    return payload


def _log_tool(
    audit: AuditLogger,
    name: str,
    result: ToolResult,
    extra: Optional[Dict[str, Any]] = None,
) -> None:
    data: Dict[str, Any] = {
        "tool": name,
        "ok": result.ok,
        "message": result.message,
        "data": result.data,
    }
    if extra:
        data.update(extra)
    audit.log(AuditEvent(event_type="tool_result", message=f"Tool {name} executed.", data=data))


# ---------------------------------------------------------------------------
# Tool handlers
# Each handler: extract args → build ToolResult → _dispatch (log + callback)
# ---------------------------------------------------------------------------

async def tool_open_app(params: FunctionCallParams, ctx: ToolContext) -> None:
    result = open_app(ctx.config, {"app_name": params.arguments.get("app_name", "")})
    await _dispatch("open_app", result, params, ctx)


async def tool_focus_window(params: FunctionCallParams, ctx: ToolContext) -> None:
    result = focus_window({"window_name": params.arguments.get("window_name", "")})
    await _dispatch("focus_window", result, params, ctx)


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
        await _dispatch("close_app", result, params, ctx, extra={"requires_confirmation": True})
        return

    result = confirm_close_app({"process_name": process_name})
    await _dispatch("close_app", result, params, ctx)


async def tool_confirm_action(params: FunctionCallParams, ctx: ToolContext) -> None:
    action_id = params.arguments.get("action_id", "")
    pending = ctx.permissions.consume(action_id)
    if not pending:
        await _dispatch("confirm_action", ToolResult(False, "No pending action found."), params, ctx)
        return

    if pending.tool_name == "close_app":
        result = confirm_close_app(pending.args)
    elif pending.tool_name == "write_file":
        result = write_file(pending.args)
    elif pending.tool_name == "run_command":
        result = run_command(pending.args)
    else:
        result = ToolResult(False, f"Unsupported pending action: {pending.tool_name}")

    await _dispatch("confirm_action", result, params, ctx, extra={"action_id": action_id})


async def tool_type_text(params: FunctionCallParams, ctx: ToolContext) -> None:
    result = type_text({"text": params.arguments.get("text", ""), "window_name": params.arguments.get("window_name")})
    await _dispatch("type_text", result, params, ctx)


async def tool_open_url(params: FunctionCallParams, ctx: ToolContext) -> None:
    result = open_url({"url": params.arguments.get("url", "")})
    await _dispatch("open_url", result, params, ctx)


async def tool_search_web(params: FunctionCallParams, ctx: ToolContext) -> None:
    result = search_web({"query": params.arguments.get("query", "")})
    await _dispatch("search_web", result, params, ctx)


async def tool_start_timer(params: FunctionCallParams, ctx: ToolContext) -> None:
    result = start_timer({"minutes": params.arguments.get("minutes", 0)})
    await _dispatch("start_timer", result, params, ctx)


async def tool_open_path(params: FunctionCallParams, ctx: ToolContext) -> None:
    result = open_path({"path": params.arguments.get("path", "")})
    await _dispatch("open_path", result, params, ctx)


async def tool_list_monitors(params: FunctionCallParams, ctx: ToolContext) -> None:
    if not ctx.config.privacy.screen_awareness_enabled or not ctx.config.screen.enabled:
        await _dispatch("list_monitors", ToolResult(False, "Screen capture is disabled."), params, ctx)
        return
    await _dispatch("list_monitors", list_monitors({}), params, ctx)


async def tool_capture_screen(params: FunctionCallParams, ctx: ToolContext) -> None:
    if not ctx.config.privacy.screen_awareness_enabled or not ctx.config.screen.enabled:
        await _dispatch("capture_screen", ToolResult(False, "Screen capture is disabled."), params, ctx)
        return

    args = dict(params.arguments)
    args.setdefault("monitor", ctx.config.screen.default_monitor)
    args.setdefault("max_width", ctx.config.screen.max_width)
    args.setdefault("max_height", ctx.config.screen.max_height)
    result = capture_screen(args)
    if not result.ok or not result.data:
        await _dispatch("capture_screen", result, params, ctx)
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
    await _dispatch("capture_screen", result, params, ctx)


async def tool_move_mouse(params: FunctionCallParams, ctx: ToolContext) -> None:
    await _dispatch("move_mouse", move_mouse(dict(params.arguments)), params, ctx)


async def tool_click_mouse(params: FunctionCallParams, ctx: ToolContext) -> None:
    await _dispatch("click_mouse", click_mouse(dict(params.arguments)), params, ctx)


async def tool_scroll_mouse(params: FunctionCallParams, ctx: ToolContext) -> None:
    await _dispatch("scroll_mouse", scroll_mouse(dict(params.arguments)), params, ctx)


async def tool_key_combo(params: FunctionCallParams, ctx: ToolContext) -> None:
    await _dispatch("key_combo", key_combo(dict(params.arguments)), params, ctx)


async def tool_press_key(params: FunctionCallParams, ctx: ToolContext) -> None:
    await _dispatch("press_key", press_key(dict(params.arguments)), params, ctx)


async def tool_select_all(params: FunctionCallParams, ctx: ToolContext) -> None:
    await _dispatch("select_all", select_all({}), params, ctx)


async def tool_delete_selection(params: FunctionCallParams, ctx: ToolContext) -> None:
    await _dispatch("delete_selection", delete_selection({}), params, ctx)


async def tool_replace_text(params: FunctionCallParams, ctx: ToolContext) -> None:
    await _dispatch("replace_text", replace_text({"text": params.arguments.get("text", "")}), params, ctx)


async def tool_list_running_apps(params: FunctionCallParams, ctx: ToolContext) -> None:
    await _dispatch("list_running_apps", list_running_apps({}), params, ctx)


async def tool_detect_active_app(params: FunctionCallParams, ctx: ToolContext) -> None:
    if not ctx.config.privacy.screen_awareness_enabled:
        await _dispatch("detect_active_app", ToolResult(False, "Screen awareness is disabled."), params, ctx)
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

    await _dispatch("detect_active_app", result, params, ctx, extra=extra or None)


async def tool_detect_camera_presence_mood(params: FunctionCallParams, ctx: ToolContext) -> None:
    if not ctx.config.privacy.camera_awareness_enabled or not ctx.config.camera.enabled:
        await _dispatch("detect_camera_presence_mood", ToolResult(False, "Camera awareness is disabled."), params, ctx)
        return

    if not ctx.camera:
        await _dispatch("detect_camera_presence_mood", ToolResult(False, "Camera analyzer not available."), params, ctx)
        return

    presence = ctx.camera.analyze()
    result = ToolResult(
        True,
        "Camera presence analyzed.",
        data={"present": presence.present, "mood_hint": presence.mood_hint, "details": presence.details},
    )
    await _dispatch("detect_camera_presence_mood", result, params, ctx)


async def tool_set_mode(params: FunctionCallParams, ctx: ToolContext) -> None:
    mode = params.arguments.get("mode", "normal")
    ctx.state.mode = mode
    await _dispatch("set_mode", ToolResult(True, f"Mode set to {mode}."), params, ctx)


# ---------------------------------------------------------------------------
# Confirmation-gated helper — re-used by destructive tools.
# ---------------------------------------------------------------------------

async def _confirm_or_run(
    name: str,
    args: Dict[str, Any],
    runner: Any,
    summary: str,
    params: FunctionCallParams,
    ctx: ToolContext,
) -> None:
    if ctx.permissions.requires_confirmation(name):
        pending = ctx.permissions.create_pending(name, args)
        result = ToolResult(
            True,
            summary,
            data={"action_id": pending.action_id},
            requires_confirmation=True,
        )
        await _dispatch(name, result, params, ctx, extra={"requires_confirmation": True})
        return
    await _dispatch(name, runner(args), params, ctx)


async def tool_window_action(params: FunctionCallParams, ctx: ToolContext) -> None:
    await _dispatch("window_action", window_action(dict(params.arguments)), params, ctx)


async def tool_read_file(params: FunctionCallParams, ctx: ToolContext) -> None:
    await _dispatch("read_file", read_file({"path": params.arguments.get("path", "")}), params, ctx)


async def tool_write_file(params: FunctionCallParams, ctx: ToolContext) -> None:
    args = {
        "path": params.arguments.get("path", ""),
        "content": params.arguments.get("content", ""),
        "append": params.arguments.get("append", False),
    }
    await _confirm_or_run(
        "write_file", args, write_file,
        f"Confirmation required to write {args['path']}.", params, ctx,
    )


async def tool_list_directory(params: FunctionCallParams, ctx: ToolContext) -> None:
    await _dispatch("list_directory", list_directory({"path": params.arguments.get("path", "~")}), params, ctx)


async def tool_get_clipboard(params: FunctionCallParams, ctx: ToolContext) -> None:
    await _dispatch("get_clipboard", get_clipboard({}), params, ctx)


async def tool_set_clipboard(params: FunctionCallParams, ctx: ToolContext) -> None:
    await _dispatch("set_clipboard", set_clipboard({"text": params.arguments.get("text", "")}), params, ctx)


async def tool_media_control(params: FunctionCallParams, ctx: ToolContext) -> None:
    await _dispatch("media_control", media_control({"action": params.arguments.get("action", "")}), params, ctx)


async def tool_set_volume(params: FunctionCallParams, ctx: ToolContext) -> None:
    await _dispatch("set_volume", set_volume(dict(params.arguments)), params, ctx)


async def tool_get_datetime(params: FunctionCallParams, ctx: ToolContext) -> None:
    await _dispatch("get_datetime", get_datetime({}), params, ctx)


async def tool_wait(params: FunctionCallParams, ctx: ToolContext) -> None:
    await _dispatch("wait", wait({"seconds": params.arguments.get("seconds", 0)}), params, ctx)


async def tool_run_command(params: FunctionCallParams, ctx: ToolContext) -> None:
    args = {
        "command": params.arguments.get("command", ""),
        "timeout": params.arguments.get("timeout", 30),
    }
    await _confirm_or_run(
        "run_command", args, run_command,
        f"Confirmation required to run: {args['command']}", params, ctx,
    )
