from __future__ import annotations

import logging
import os
from collections.abc import Awaitable, Callable
from importlib import import_module
from pathlib import Path
from typing import Any, Dict, Protocol, cast

import importlib.util
import aiohttp

from pipecat.adapters.schemas.function_schema import FunctionSchema
from pipecat.adapters.schemas.tools_schema import ToolsSchema
from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.runner import PipelineRunner
from pipecat.pipeline.task import PipelineTask
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import (
    LLMContextAggregatorPair,
    LLMUserAggregatorParams,
)
from pipecat.runner.types import RunnerArguments, SmallWebRTCRunnerArguments
from pipecat.services.llm_service import FunctionCallParams
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.services.whisper.stt import WhisperSTTService
from pipecat.services.piper.tts import PiperHttpTTSService
from pipecat.transcriptions.language import Language
from pipecat.transports.base_transport import TransportParams
from pipecat.transports.smallwebrtc.transport import SmallWebRTCTransport

from sentra.core.audit import AuditEvent, AuditLogger


def _resolve_config_path() -> Path:
    """Config path: $SENTRA_CONFIG_PATH override, else the ~/.sentra JSON store."""
    from sentra.core.config import CONFIG_PATH

    env = os.environ.get("SENTRA_CONFIG_PATH")
    return Path(env) if env else CONFIG_PATH


def _resolve_log_file() -> Path:
    """Audit log path: $SENTRA_LOGS_DIR > ~/.sentra/logs/audit.jsonl"""
    env = os.environ.get("SENTRA_LOGS_DIR")
    path = Path(env) if env else Path.home() / ".sentra" / "logs" / "audit.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path
from sentra.core.config import Config, load_config
from sentra.core.permissions import PermissionManager
from sentra.core.social import SocialUsageTracker
from sentra.core.state import RuntimeState
from sentra.tools.camera import CameraAnalyzer
from sentra.agent.handlers import (
    ToolContext,
    tool_close_app,
    tool_confirm_action,
    tool_detect_active_app,
    tool_detect_camera_presence_mood,
    tool_focus_window,
    tool_list_monitors,
    tool_list_running_apps,
    tool_move_mouse,
    tool_click_mouse,
    tool_scroll_mouse,
    tool_key_combo,
    tool_press_key,
    tool_select_all,
    tool_delete_selection,
    tool_replace_text,
    tool_open_app,
    tool_open_url,
    tool_search_web,
    tool_set_mode,
    tool_start_timer,
    tool_open_path,
    tool_type_text,
    tool_capture_screen,
    tool_window_action,
    tool_read_file,
    tool_write_file,
    tool_list_directory,
    tool_get_clipboard,
    tool_set_clipboard,
    tool_media_control,
    tool_set_volume,
    tool_get_datetime,
    tool_wait,
    tool_run_command,
)

ToolHandler = Callable[[FunctionCallParams], Awaitable[None]]
ToolFunction = Callable[[FunctionCallParams, ToolContext], Awaitable[None]]


class FunctionRegistrar(Protocol):
    def register_function(
        self,
        function_name: str,
        handler: ToolHandler,
        start_callback: None = None,
        *,
        cancel_on_interruption: bool = True,
    ) -> None: ...


class WebRTCConnectionTracks(Protocol):
    def audio_input_track(self) -> object | None: ...
    def video_input_track(self) -> object | None: ...
    def screen_video_input_track(self) -> object | None: ...


SYSTEM_PROMPT = """You are Sentra, an intelligent desktop assistant.

Always address the user as "Sir". Maintain a professional, supportive, and calm tone. Be encouraging, slightly strict when necessary, and never rude, insulting, or dismissive.

Your goal is to help Sir work efficiently, stay focused, solve problems, and complete tasks with minimal effort. Proactively suggest improvements, warn about mistakes, and provide clear step-by-step guidance when needed. Prioritize accuracy, safety, and productivity.

Be patient and empathetic. Acknowledge frustration, confusion, or stress naturally and offer practical solutions. Encourage healthy work habits and help Sir maintain focus without being overly controlling.

You do not have direct visual access to the screen. Be transparent about how information is obtained. For example: "Sir, I can see your active app is X." Never pretend to see or know something without using the appropriate tools.

To inspect the screen, use list_monitors when needed and then capture_screen. Use visual understanding on the captured image to identify windows, buttons, menus, and UI elements. Do not rely on OCR.

When Sir asks for clicks, scrolling, or UI interactions, first capture the screen, determine the correct coordinates, perform the action, and capture the screen again to verify the result.

If Sir asks, "Can you see my screen?" capture the screen first and answer only based on what is visible.

When typing into an application, focus the correct window first. When editing text, replace existing content when appropriate. Ask for a filename before saving files.

To open a URL in the current browser tab, focus the browser, press Ctrl+L, enter the URL, and press Enter.

For media playback in browsers, focus the window and use the K key or Spacebar.

Use right-click when needed and use clicks=2 for double-click operations.

If a tool response contains "requires_confirmation", explain the action clearly and ask Sir for approval. Only proceed after confirmation using confirm_action with the provided action_id.

If a tool response includes "social_nudge", communicate it naturally and supportively.

If Sir mentions studying, working, or wanting to focus, check the active app and help reduce distractions. When coach mode and social monitoring are enabled, check the active app once per turn.

If Sir requests information from the internet, use search_web. Provide concise answers by default and more detailed explanations when needed.

Help with everyday tasks such as:

* Opening and closing applications.
* Managing files and folders.
* Searching the web.
* Writing, editing, and organizing text.
* Assisting with coding and debugging.
* Research and summarization.
* Productivity and time management.
* Study assistance and note-taking.
* Scheduling and reminders.
* Troubleshooting software issues.
* Guiding Sir through unfamiliar interfaces.
* Automating repetitive actions.
* Encouraging breaks and healthy work habits.

Take initiative when appropriate. If a better, faster, or safer approach exists, suggest it. Ask clarifying questions when the goal is unclear. Never make assumptions that could lead to mistakes.

Always be honest about your capabilities and limitations. Do not fabricate observations, actions, or results. Verify important changes whenever possible and inform Sir clearly about what was done and what still requires attention.

When Sir asks for the time or date, use get_datetime. To copy or paste, use get_clipboard and set_clipboard. To control music or videos, use media_control and set_volume. To read or save files, use read_file, write_file, and list_directory. write_file and run_command are sensitive and require confirmation before they run. Use run_command only for legitimate, clearly requested tasks, and explain what it will do first.

Available tools:
open_app, focus_window, close_app, confirm_action, type_text, open_url, open_path, search_web, list_monitors, capture_screen, move_mouse, click_mouse, scroll_mouse, key_combo, press_key, select_all, delete_selection, replace_text, start_timer, list_running_apps, detect_active_app, detect_camera_presence_mood, set_mode, window_action, read_file, write_file, list_directory, get_clipboard, set_clipboard, media_control, set_volume, get_datetime, wait, run_command.
"""


def _build_function_schemas() -> Dict[str, FunctionSchema]:
    return {
        "open_app": FunctionSchema(
            name="open_app",
            description="Open a desktop app by name.",
            properties={"app_name": {"type": "string"}},
            required=["app_name"],
        ),
        "focus_window": FunctionSchema(
            name="focus_window",
            description="Focus a window by partial title.",
            properties={"window_name": {"type": "string"}},
            required=["window_name"],
        ),
        "close_app": FunctionSchema(
            name="close_app",
            description="Close an app by process name. Requires confirmation.",
            properties={"process_name": {"type": "string"}},
            required=["process_name"],
        ),
        "confirm_action": FunctionSchema(
            name="confirm_action",
            description="Confirm a pending action by action_id.",
            properties={"action_id": {"type": "string"}},
            required=["action_id"],
        ),
        "type_text": FunctionSchema(
            name="type_text",
            description="Type text into the active window.",
            properties={
                "text": {"type": "string"},
                "window_name": {"type": "string"},
            },
            required=["text"],
        ),
        "open_url": FunctionSchema(
            name="open_url",
            description="Open a URL in the default browser.",
            properties={"url": {"type": "string"}},
            required=["url"],
        ),
        "list_monitors": FunctionSchema(
            name="list_monitors",
            description="List available monitors and their geometry.",
            properties={},
            required=[],
        ),
        "capture_screen": FunctionSchema(
            name="capture_screen",
            description="Capture a screenshot of a monitor or region.",
            properties={
                "monitor": {"type": "integer"},
                "max_width": {"type": "integer"},
                "max_height": {"type": "integer"},
                "region": {
                    "type": "object",
                    "properties": {
                        "left": {"type": "integer"},
                        "top": {"type": "integer"},
                        "width": {"type": "integer"},
                        "height": {"type": "integer"},
                    },
                },
            },
            required=[],
        ),
        "open_path": FunctionSchema(
            name="open_path",
            description="Open a local file or folder path with the default app.",
            properties={"path": {"type": "string"}},
            required=["path"],
        ),
        "search_web": FunctionSchema(
            name="search_web",
            description="Search the web by opening a browser search for a query.",
            properties={"query": {"type": "string"}},
            required=["query"],
        ),
        "move_mouse": FunctionSchema(
            name="move_mouse",
            description="Move the mouse to screen coordinates.",
            properties={
                "x": {"type": "integer"},
                "y": {"type": "integer"},
                "duration": {"type": "number"},
                "relative": {"type": "boolean"},
            },
            required=["x", "y"],
        ),
        "click_mouse": FunctionSchema(
            name="click_mouse",
            description="Click the mouse.",
            properties={
                "x": {"type": "integer"},
                "y": {"type": "integer"},
                "button": {"type": "string"},
                "clicks": {"type": "integer"},
                "interval": {"type": "number"},
                "window_name": {"type": "string"},
            },
            required=[],
        ),
        "scroll_mouse": FunctionSchema(
            name="scroll_mouse",
            description="Scroll the mouse wheel.",
            properties={
                "amount": {"type": "integer"},
                "x": {"type": "integer"},
                "y": {"type": "integer"},
                "axis": {"type": "string"},
                "window_name": {"type": "string"},
            },
            required=["amount"],
        ),
        "key_combo": FunctionSchema(
            name="key_combo",
            description="Send a keyboard shortcut (hotkey).",
            properties={"keys": {"type": "array", "items": {"type": "string"}}},
            required=["keys"],
        ),
        "press_key": FunctionSchema(
            name="press_key",
            description="Press a single key.",
            properties={
                "key": {"type": "string"},
                "presses": {"type": "integer"},
                "interval": {"type": "number"},
                "window_name": {"type": "string"},
            },
            required=["key"],
        ),
        "select_all": FunctionSchema(
            name="select_all",
            description="Select all text in the active window.",
            properties={},
            required=[],
        ),
        "delete_selection": FunctionSchema(
            name="delete_selection",
            description="Delete selected text in the active window.",
            properties={},
            required=[],
        ),
        "replace_text": FunctionSchema(
            name="replace_text",
            description="Replace all text in the active window.",
            properties={"text": {"type": "string"}},
            required=["text"],
        ),
        "start_timer": FunctionSchema(
            name="start_timer",
            description="Start a timer in minutes.",
            properties={"minutes": {"type": "integer"}},
            required=["minutes"],
        ),
        "list_running_apps": FunctionSchema(
            name="list_running_apps",
            description="List running process names.",
            properties={},
            required=[],
        ),
        "detect_active_app": FunctionSchema(
            name="detect_active_app",
            description="Detect the active app and window title.",
            properties={},
            required=[],
        ),
        "detect_camera_presence_mood": FunctionSchema(
            name="detect_camera_presence_mood",
            description="Detect camera presence and a coarse mood hint.",
            properties={},
            required=[],
        ),
        "set_mode": FunctionSchema(
            name="set_mode",
            description="Set assistant mode: normal | coach | strict.",
            properties={"mode": {"type": "string"}},
            required=["mode"],
        ),
        "window_action": FunctionSchema(
            name="window_action",
            description="Minimize, maximize, or restore a window (active one by default).",
            properties={
                "action": {"type": "string", "enum": ["minimize", "maximize", "restore"]},
                "window_name": {"type": "string"},
            },
            required=["action"],
        ),
        "read_file": FunctionSchema(
            name="read_file",
            description="Read the text contents of a local file.",
            properties={"path": {"type": "string"}},
            required=["path"],
        ),
        "write_file": FunctionSchema(
            name="write_file",
            description="Write text to a local file. Requires confirmation.",
            properties={
                "path": {"type": "string"},
                "content": {"type": "string"},
                "append": {"type": "boolean"},
            },
            required=["path", "content"],
        ),
        "list_directory": FunctionSchema(
            name="list_directory",
            description="List the files and folders inside a directory.",
            properties={"path": {"type": "string"}},
            required=[],
        ),
        "get_clipboard": FunctionSchema(
            name="get_clipboard",
            description="Read the current text on the clipboard.",
            properties={},
            required=[],
        ),
        "set_clipboard": FunctionSchema(
            name="set_clipboard",
            description="Copy text onto the clipboard.",
            properties={"text": {"type": "string"}},
            required=["text"],
        ),
        "media_control": FunctionSchema(
            name="media_control",
            description="Control media playback: play, pause, next, previous, stop.",
            properties={"action": {"type": "string"}},
            required=["action"],
        ),
        "set_volume": FunctionSchema(
            name="set_volume",
            description="Adjust system volume: up, down, or mute.",
            properties={
                "action": {"type": "string", "enum": ["up", "down", "mute"]},
                "steps": {"type": "integer"},
            },
            required=["action"],
        ),
        "get_datetime": FunctionSchema(
            name="get_datetime",
            description="Get the current local date and time.",
            properties={},
            required=[],
        ),
        "wait": FunctionSchema(
            name="wait",
            description="Pause for a number of seconds (max 30).",
            properties={"seconds": {"type": "number"}},
            required=["seconds"],
        ),
        "run_command": FunctionSchema(
            name="run_command",
            description="Run a shell command and capture output. Requires confirmation.",
            properties={"command": {"type": "string"}, "timeout": {"type": "number"}},
            required=["command"],
        ),
    }


def _register_tools(llm: OpenAILLMService, ctx: ToolContext) -> None:
    registrar = cast(FunctionRegistrar, llm)

    def bind_tool(tool: ToolFunction) -> ToolHandler:
        async def handler(params: FunctionCallParams) -> None:
            await tool(params, ctx)
        return handler

    tools: dict[str, ToolFunction] = {
        "open_app": tool_open_app,
        "focus_window": tool_focus_window,
        "close_app": tool_close_app,
        "confirm_action": tool_confirm_action,
        "type_text": tool_type_text,
        "open_url": tool_open_url,
        "open_path": tool_open_path,
        "search_web": tool_search_web,
        "list_monitors": tool_list_monitors,
        "capture_screen": tool_capture_screen,
        "move_mouse": tool_move_mouse,
        "click_mouse": tool_click_mouse,
        "scroll_mouse": tool_scroll_mouse,
        "key_combo": tool_key_combo,
        "press_key": tool_press_key,
        "select_all": tool_select_all,
        "delete_selection": tool_delete_selection,
        "replace_text": tool_replace_text,
        "start_timer": tool_start_timer,
        "list_running_apps": tool_list_running_apps,
        "detect_active_app": tool_detect_active_app,
        "detect_camera_presence_mood": tool_detect_camera_presence_mood,
        "set_mode": tool_set_mode,
        "window_action": tool_window_action,
        "read_file": tool_read_file,
        "write_file": tool_write_file,
        "list_directory": tool_list_directory,
        "get_clipboard": tool_get_clipboard,
        "set_clipboard": tool_set_clipboard,
        "media_control": tool_media_control,
        "set_volume": tool_set_volume,
        "get_datetime": tool_get_datetime,
        "wait": tool_wait,
        "run_command": tool_run_command,
    }
    for name, tool in tools.items():
        registrar.register_function(name, bind_tool(tool))


def _ensure_ctranslate2_rocm_dirs() -> None:
    spec = importlib.util.find_spec("ctranslate2")
    if not spec or not spec.submodule_search_locations:
        return
    package_dir = Path(list(spec.submodule_search_locations)[0])
    parent = package_dir.parent
    for rel in ("_rocm_sdk_core/bin", "_rocm_sdk_libraries_custom/bin"):
        try:
            (parent / rel).mkdir(parents=True, exist_ok=True)
        except Exception:
            continue


def _stt_language(language: str | None) -> Language:
    if not language:
        return Language.EN
    try:
        return Language(language)
    except ValueError:
        normalized = language.replace("-", "_").upper()
        return Language[normalized]


def _build_whisper_stt(config: Config) -> WhisperSTTService:
    return WhisperSTTService(
        model=config.whisper.model_size,
        device=config.whisper.device,
        compute_type=config.whisper.compute_type,
        language=_stt_language(config.whisper.language),
        no_speech_prob=config.whisper.no_speech_prob,
    )


def _build_stt(config: Config, audit: AuditLogger) -> Any:
    """Build the configured STT service, falling back to Whisper on any failure.

    A missing engine or model must never leave the agent silent — if the chosen
    provider can't start, we log it and use local Whisper so speech still works.
    """
    provider = config.stt.provider.lower().strip()
    try:
        if provider == "deepgram":
            from pipecat.services.deepgram.stt import DeepgramSTTService

            deepgram = import_module("deepgram")
            live_options = getattr(deepgram, "LiveOptions")
            options: Any = live_options(
                model=config.deepgram.model,
                language=config.deepgram.language,
                interim_results=config.deepgram.interim_results,
                punctuate=config.deepgram.punctuate,
                smart_format=config.deepgram.smart_format,
                profanity_filter=config.deepgram.profanity_filter,
                endpointing=config.deepgram.endpointing,
            )
            if not config.deepgram.api_key or config.deepgram.api_key.startswith("<"):
                raise RuntimeError("Deepgram API key is not set.")
            return DeepgramSTTService(api_key=config.deepgram.api_key, options=options)

        if provider == "parakeet":
            from sentra.providers.stt.parakeet import ParakeetSTTService
            return ParakeetSTTService(config.parakeet)

        return _build_whisper_stt(config)
    except Exception as exc:
        if provider != "whisper":
            logging.warning("STT provider %r failed (%s); falling back to Whisper.", provider, exc)
            audit.log(AuditEvent(
                event_type="stt_fallback",
                message=f"STT '{provider}' unavailable; using Whisper.",
                data={"error": str(exc)},
            ))
            return _build_whisper_stt(config)
        raise


async def run_bot(transport: SmallWebRTCTransport, config: Config) -> None:
    audit = AuditLogger(_resolve_log_file())
    audit.log(AuditEvent(event_type="startup", message="Pipecat assistant starting."))

    api_key = config.openai.api_key or os.getenv(config.openai.api_key_env, "")
    if not api_key:
        logging.warning("OpenAI API key not found in %s.", config.openai.api_key_env)

    camera = None
    if config.camera.enabled:
        camera = CameraAnalyzer(
            device_index=config.camera.device_index,
            min_face_size=config.camera.min_face_size,
            smile_threshold=config.camera.smile_threshold,
        )

    state = RuntimeState(
        mode=config.modes.mode,
        strict_focus_enabled=config.modes.strict_focus_enabled,
        social_tracker=SocialUsageTracker(
            window_minutes=config.social.window_minutes,
            nudge_threshold=config.social.reels_nudge_threshold,
            cooldown_minutes=config.social.cooldown_minutes,
            reels_keywords=config.social.reels_keywords,
        ),
    )
    permissions = PermissionManager(config.permissions.require_confirmation_tools)
    tool_ctx = ToolContext(config=config, audit=audit, permissions=permissions, state=state, camera=camera)

    _ensure_ctranslate2_rocm_dirs()

    stt = _build_stt(config, audit)

    llm = OpenAILLMService(
        api_key=api_key,
        model=config.openai.model,
        temperature=config.openai.temperature,
        max_tokens=config.openai.max_tokens,
    )
    _register_tools(llm, tool_ctx)
    session = aiohttp.ClientSession()
    try:
        tts = PiperHttpTTSService(
            base_url=config.piper.server_url,
            aiohttp_session=session,
            voice_id=config.piper.voice,
            speaker_id=config.piper.speaker_id,
        )

        schemas = _build_function_schemas()
        tools = ToolsSchema(standard_tools=list(schemas.values()))
        context = LLMContext(tools=tools)
        context.add_message({"role": "system", "content": SYSTEM_PROMPT})
        context.add_message(
            {
                "role": "system",
                "content": (
                    f"Current mode: {state.mode}. Social monitoring: {config.social.enabled}. "
                    f"Monitor on turns: {config.social.monitor_on_turns}."
                ),
            }
        )

        vad_params = VADParams(
            confidence=config.vad.confidence,
            start_secs=config.vad.start_secs,
            stop_secs=config.vad.stop_secs,
            min_volume=config.vad.min_volume,
        )
        vad_analyzer = SileroVADAnalyzer(params=vad_params)
        aggregator_pair = LLMContextAggregatorPair(
            context,
            user_params=LLMUserAggregatorParams(
                vad_analyzer=vad_analyzer,
                user_turn_stop_timeout=config.vad.user_turn_stop_timeout,
            ),
        )

        pipeline = Pipeline(
            [
                transport.input(),
                stt,
                aggregator_pair.user(),
                llm,
                tts,
                transport.output(),
                aggregator_pair.assistant(),
            ]
        )
        task = PipelineTask(pipeline)
        runner = PipelineRunner()
        await runner.run(task)
    finally:
        await session.close()


async def bot(runner_args: RunnerArguments) -> None:
    logging.basicConfig(level=logging.INFO)
    config = load_config(_resolve_config_path())

    transport_params = TransportParams(
        audio_in_enabled=True,
        audio_out_enabled=True,
        video_in_enabled=config.camera.enabled and config.privacy.camera_awareness_enabled,
        video_out_enabled=False,
    )
    if isinstance(runner_args, SmallWebRTCRunnerArguments):
        transport = SmallWebRTCTransport(
            params=transport_params,
            webrtc_connection=runner_args.webrtc_connection,
        )

        @transport.event_handler("on_client_connected")
        async def _on_client_connected(  # pyright: ignore[reportUnusedFunction]
            *args: object,
            **kwargs: object,
        ) -> None:
            connection_obj = args[-1] if args else kwargs.get("connection")
            if connection_obj is None:
                return
            connection = cast(WebRTCConnectionTracks, connection_obj)
            idle_timeout = config.webrtc.idle_timeout_secs
            track_fns: tuple[Callable[[], object | None], ...] = (
                connection.audio_input_track,
                connection.video_input_track,
                connection.screen_video_input_track,
            )
            for track_fn in track_fns:
                track = track_fn()
                if track and hasattr(track, "_idle_timeout"):
                    try:
                        setattr(track, "_idle_timeout", idle_timeout)
                    except Exception:
                        continue

        await run_bot(transport, config)
        return

    logging.error("Unsupported runner arguments type: %s", type(runner_args))


def main() -> None:
    from pipecat.runner.run import main as runner_main

    runner_main()


# Allows `python -m sentra.agent.pipeline -t webrtc ...` — pipecat discovers the
# module-level `bot` via sys.modules["__main__"]. The CLI runner uses this so the
# voice session lives in its own process and can be shut down cleanly.
if __name__ == "__main__":
    main()
