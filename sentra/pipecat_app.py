from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Dict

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
from pipecat.services.openai.llm import OpenAILLMService
from pipecat.services.whisper.stt import WhisperSTTService
from pipecat.services.piper.tts import PiperHttpTTSService
from pipecat.transports.base_transport import TransportParams
from pipecat.transports.smallwebrtc.transport import SmallWebRTCTransport

from sentra.audit import AuditEvent, AuditLogger
from sentra.camera import CameraAnalyzer
from sentra.config import Config, load_config
from sentra.permissions import PermissionManager
from sentra.pipecat_tools import (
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
)
from sentra.social import SocialUsageTracker
from sentra.state import RuntimeState


SYSTEM_PROMPT = """You are Sentra, a desktop assistant.
Always address the user as "Boss".
Be supportive, slightly strict, never insulting.
If you use screen or camera awareness, be transparent: "Boss, I can see your active app is X."
You do not have direct visual access to the screen contents. To see the screen, call list_monitors (if needed) and then capture_screen.
Use vision on the captured image to locate UI elements. Do not use OCR tools.
When the user asks you to click, scroll, or interact with the UI, first capture_screen, decide coordinates, then use move_mouse/click_mouse/scroll_mouse.
After actions that change the UI, capture_screen again to confirm the result.
If the user asks "Can you see my screen?" or similar, call capture_screen first, then answer based on what you can see.
If a tool result includes "requires_confirmation": ask the user to confirm.
If the user confirms, call confirm_action with action_id.
If the user declines, respond gently and offer a focus timer.
If a tool result includes "social_nudge", say it to the user.
If the user says they are studying, call detect_active_app first.
If coach mode is enabled and social monitoring is enabled, call detect_active_app once per user turn.
If the user asks to search the web, call search_web with their query.
When the user asks to type into a specific app, focus the window first using focus_window, then type_text.
When the user wants to open a URL inside the current browser tab, focus the browser, use key_combo ctrl+l, type_text, then press_key "enter".
If the user asks to edit or remove text, use select_all + type_text (or replace_text) to overwrite.
If the user asks to save a file, ask for a filename and use key_combo with ctrl+s, then type_text for filename.
For media playback in a browser, focus the window and press_key with key "k" or "space".
Use click_mouse with button="right" for right click and clicks=2 for double click.
Tools you can use: open_app, focus_window, close_app, confirm_action, type_text, open_url, open_path, search_web, list_monitors, capture_screen, move_mouse, click_mouse, scroll_mouse, key_combo, press_key, select_all, delete_selection, replace_text, start_timer, list_running_apps, detect_active_app, detect_camera_presence_mood, set_mode.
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
    }


def _register_tools(llm: OpenAILLMService, ctx: ToolContext) -> None:
    llm.register_function("open_app", lambda p: tool_open_app(p, ctx))
    llm.register_function("focus_window", lambda p: tool_focus_window(p, ctx))
    llm.register_function("close_app", lambda p: tool_close_app(p, ctx))
    llm.register_function("confirm_action", lambda p: tool_confirm_action(p, ctx))
    llm.register_function("type_text", lambda p: tool_type_text(p, ctx))
    llm.register_function("open_url", lambda p: tool_open_url(p, ctx))
    llm.register_function("open_path", lambda p: tool_open_path(p, ctx))
    llm.register_function("search_web", lambda p: tool_search_web(p, ctx))
    llm.register_function("list_monitors", lambda p: tool_list_monitors(p, ctx))
    llm.register_function("capture_screen", lambda p: tool_capture_screen(p, ctx))
    llm.register_function("move_mouse", lambda p: tool_move_mouse(p, ctx))
    llm.register_function("click_mouse", lambda p: tool_click_mouse(p, ctx))
    llm.register_function("scroll_mouse", lambda p: tool_scroll_mouse(p, ctx))
    llm.register_function("key_combo", lambda p: tool_key_combo(p, ctx))
    llm.register_function("press_key", lambda p: tool_press_key(p, ctx))
    llm.register_function("select_all", lambda p: tool_select_all(p, ctx))
    llm.register_function("delete_selection", lambda p: tool_delete_selection(p, ctx))
    llm.register_function("replace_text", lambda p: tool_replace_text(p, ctx))
    llm.register_function("start_timer", lambda p: tool_start_timer(p, ctx))
    llm.register_function("list_running_apps", lambda p: tool_list_running_apps(p, ctx))
    llm.register_function("detect_active_app", lambda p: tool_detect_active_app(p, ctx))
    llm.register_function("detect_camera_presence_mood", lambda p: tool_detect_camera_presence_mood(p, ctx))
    llm.register_function("set_mode", lambda p: tool_set_mode(p, ctx))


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


async def run_bot(transport: SmallWebRTCTransport, config: Config) -> None:
    audit = AuditLogger(Path("logs/audit.jsonl"))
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

    stt_provider = config.stt.provider.lower().strip()
    if stt_provider == "deepgram":
        from deepgram import LiveOptions
        from pipecat.services.deepgram.stt import DeepgramSTTService

        endpointing = config.deepgram.endpointing
        options = LiveOptions(
            model=config.deepgram.model,
            language=config.deepgram.language,
            interim_results=config.deepgram.interim_results,
            punctuate=config.deepgram.punctuate,
            smart_format=config.deepgram.smart_format,
            profanity_filter=config.deepgram.profanity_filter,
            endpointing=endpointing,
        )
        stt = DeepgramSTTService(
            api_key=config.deepgram.api_key,
            options=options,
        )
    else:
        stt = WhisperSTTService(
            model=config.stt.model_size,
            device=config.stt.device,
            compute_type=config.stt.compute_type,
            language=config.stt.language,
            no_speech_prob=config.stt.no_speech_prob,
        )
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
    config = load_config(Path("config.yaml"))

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
        async def _on_client_connected(*args, **kwargs):  # type: ignore[override]
            connection = args[-1] if args else kwargs.get("connection")
            if not connection:
                return
            idle_timeout = config.webrtc.idle_timeout_secs
            for track_fn in (
                connection.audio_input_track,
                connection.video_input_track,
                connection.screen_video_input_track,
            ):
                track = track_fn()
                if track and hasattr(track, "_idle_timeout"):
                    try:
                        track._idle_timeout = idle_timeout
                    except Exception:
                        continue

        await run_bot(transport, config)
        return

    logging.error("Unsupported runner arguments type: %s", type(runner_args))


def main() -> None:
    from pipecat.runner.run import main as runner_main

    runner_main()
