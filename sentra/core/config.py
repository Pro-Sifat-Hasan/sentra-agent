from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any, Dict, List, Optional, Type, TypeVar, cast


@dataclass
class AudioConfig:
    sample_rate_hz: int = 16000
    channels: int = 1
    dtype: str = "int16"


@dataclass
class STTConfig:
    provider: str = "whisper"  # whisper | deepgram | parakeet


@dataclass
class WhisperConfig:
    model_size: str = "base"
    device: str = "cpu"
    compute_type: str = "int8"
    language: Optional[str] = "en"
    no_speech_prob: float = 0.4


@dataclass
class DeepgramConfig:
    api_key: str = ""
    model: str = "nova-2"
    language: str = "en-US"
    interim_results: bool = True
    punctuate: bool = True
    smart_format: bool = True
    profanity_filter: bool = False
    endpointing: Optional[int] = None


@dataclass
class TTSConfig:
    piper_path: str = "piper"
    model_path: str = ""
    speaker_id: Optional[int] = None


@dataclass
class PiperConfig:
    server_url: str = "http://localhost:5002"
    voice: str = "en_US-amy-medium"
    speaker_id: Optional[int] = None


@dataclass
class LLMConfig:
    provider: str = "openai"
    llama_cpp_model_path: str = ""
    max_tokens: int = 512


@dataclass
class OpenAIConfig:
    api_key_env: str = "OPENAI_API_KEY"
    api_key: str = ""
    model: str = "gpt-4o-mini"
    temperature: float = 0.3
    max_tokens: int = 512


@dataclass
class ModesConfig:
    mode: str = "coach"  # normal | coach | strict
    strict_focus_enabled: bool = False
    strict_focus_blacklist: List[str] = field(default_factory=lambda: cast(List[str], []))


@dataclass
class PrivacyConfig:
    screen_awareness_enabled: bool = True
    camera_awareness_enabled: bool = False


@dataclass
class SocialConfig:
    enabled: bool = True
    monitor_on_turns: bool = True
    window_minutes: int = 10
    reels_nudge_threshold: int = 4
    cooldown_minutes: int = 15
    reels_keywords: List[str] = field(
        default_factory=lambda: [
            "instagram",
            "facebook",
            "tiktok",
            "youtube shorts",
            "shorts",
            "reels",
        ]
    )


@dataclass
class CameraConfig:
    enabled: bool = False
    device_index: int = 0
    min_face_size: int = 60
    smile_threshold: float = 0.2


@dataclass
class ScreenConfig:
    enabled: bool = True
    default_monitor: int = 1
    max_width: int = 1280
    max_height: int = 720




@dataclass
class PermissionsConfig:
    require_confirmation_tools: List[str] = field(
        default_factory=lambda: [
            "close_app",
            "run_command",
            "write_file",
            "run_script",
            "delete_file",
            "change_system_setting",
        ]
    )


@dataclass
class HotkeyConfig:
    push_to_talk_key: str = "right shift"


@dataclass
class VADConfig:
    confidence: float = 0.5
    start_secs: float = 0.1
    stop_secs: float = 0.5
    min_volume: float = 0.2
    user_turn_stop_timeout: float = 1.0


def _default_app_mappings() -> Dict[str, Dict[str, Any]]:
    return {
        "chrome": {
            "command": "C:/Program Files/Google/Chrome/Application/chrome.exe",
            "args": [],
        },
        "edge": {
            "command": "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
            "args": [],
        },
        "notepad": {"command": "notepad.exe", "args": []},
        "calculator": {"command": "calc.exe", "args": []},
        "explorer": {"command": "explorer.exe", "args": []},
    }


@dataclass
class AppMappings:
    open_app: Dict[str, Dict[str, Any]] = field(default_factory=_default_app_mappings)
    aliases: Dict[str, str] = field(default_factory=lambda: cast(Dict[str, str], {}))


@dataclass
class ParakeetConfig:
    model_dir: str = "models/sherpa-onnx-nemo-parakeet_tdt_ctc_110m-en-36000-int8"
    num_threads: int = 2
    decoding_method: str = "greedy_search"
    debug: bool = False


@dataclass
class WebRTCConfig:
    idle_timeout_secs: float = 30.0


@dataclass
class Config:
    audio: AudioConfig = field(default_factory=AudioConfig)
    stt: STTConfig = field(default_factory=STTConfig)
    whisper: WhisperConfig = field(default_factory=WhisperConfig)
    deepgram: DeepgramConfig = field(default_factory=DeepgramConfig)
    tts: TTSConfig = field(default_factory=TTSConfig)
    piper: PiperConfig = field(default_factory=PiperConfig)
    llm: LLMConfig = field(default_factory=LLMConfig)
    openai: OpenAIConfig = field(default_factory=OpenAIConfig)
    modes: ModesConfig = field(default_factory=ModesConfig)
    privacy: PrivacyConfig = field(default_factory=PrivacyConfig)
    social: SocialConfig = field(default_factory=SocialConfig)
    camera: CameraConfig = field(default_factory=CameraConfig)
    screen: ScreenConfig = field(default_factory=ScreenConfig)
    permissions: PermissionsConfig = field(default_factory=PermissionsConfig)
    vad: VADConfig = field(default_factory=VADConfig)
    hotkey: HotkeyConfig = field(default_factory=HotkeyConfig)
    apps: AppMappings = field(default_factory=AppMappings)
    parakeet: ParakeetConfig = field(default_factory=ParakeetConfig)
    webrtc: WebRTCConfig = field(default_factory=WebRTCConfig)


# ---------------------------------------------------------------------------
# Storage location — a single auto-managed JSON store under ~/.sentra/.
# Users never edit this file directly; the CLI is the only writer.
# ---------------------------------------------------------------------------

SENTRA_DIR = Path.home() / ".sentra"
CONFIG_PATH = SENTRA_DIR / "config.json"


T = TypeVar("T")


def _load_dataclass(cls: Type[T], data: Dict[str, Any]) -> T:
    """Build *cls* from *data*, ignoring unknown keys so old/new stores stay compatible."""
    if not data:
        return cls()
    known = {f.name for f in fields(cast(Any, cls))}
    filtered = {k: v for k, v in data.items() if k in known}
    return cls(**filtered)


def _get_section(raw: Dict[str, Any], key: str) -> Dict[str, Any]:
    section = raw.get(key, {})
    return cast(Dict[str, Any], section) if isinstance(section, dict) else {}


def save_config(config: Config, path: Path = CONFIG_PATH) -> None:
    """Serialize the config to its JSON store, creating parent dirs as needed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(asdict(config), f, indent=2, ensure_ascii=False)


def load_config(path: Path = CONFIG_PATH) -> Config:
    if not path.exists():
        return Config()

    try:
        with path.open("r", encoding="utf-8") as f:
            raw = cast(Dict[str, Any], json.load(f) or {})
    except (json.JSONDecodeError, OSError):
        return Config()

    return Config(
        audio=_load_dataclass(AudioConfig, _get_section(raw, "audio")),
        stt=_load_dataclass(STTConfig, _get_section(raw, "stt")),
        whisper=_load_dataclass(WhisperConfig, _get_section(raw, "whisper")),
        deepgram=_load_dataclass(DeepgramConfig, _get_section(raw, "deepgram")),
        tts=_load_dataclass(TTSConfig, _get_section(raw, "tts")),
        piper=_load_dataclass(PiperConfig, _get_section(raw, "piper")),
        llm=_load_dataclass(LLMConfig, _get_section(raw, "llm")),
        openai=_load_dataclass(OpenAIConfig, _get_section(raw, "openai")),
        modes=_load_dataclass(ModesConfig, _get_section(raw, "modes")),
        privacy=_load_dataclass(PrivacyConfig, _get_section(raw, "privacy")),
        social=_load_dataclass(SocialConfig, _get_section(raw, "social")),
        camera=_load_dataclass(CameraConfig, _get_section(raw, "camera")),
        screen=_load_dataclass(ScreenConfig, _get_section(raw, "screen")),
        permissions=_load_dataclass(PermissionsConfig, _get_section(raw, "permissions")),
        vad=_load_dataclass(VADConfig, _get_section(raw, "vad")),
        hotkey=_load_dataclass(HotkeyConfig, _get_section(raw, "hotkey")),
        apps=_load_dataclass(AppMappings, _get_section(raw, "apps")),
        parakeet=_load_dataclass(ParakeetConfig, _get_section(raw, "parakeet")),
        webrtc=_load_dataclass(WebRTCConfig, _get_section(raw, "webrtc")),
    )
