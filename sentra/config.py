from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml


@dataclass
class AudioConfig:
    sample_rate_hz: int = 16000
    channels: int = 1
    dtype: str = "int16"


@dataclass
class STTConfig:
    model_size: str = "base"
    device: str = "cpu"
    compute_type: str = "int8"
    language: Optional[str] = "en"
    no_speech_prob: float = 0.4
    provider: str = "whisper"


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
    strict_focus_blacklist: List[str] = field(default_factory=list)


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


@dataclass
class AppMappings:
    open_app: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    aliases: Dict[str, str] = field(default_factory=dict)


@dataclass
class WebRTCConfig:
    idle_timeout_secs: float = 30.0


@dataclass
class Config:
    audio: AudioConfig = field(default_factory=AudioConfig)
    stt: STTConfig = field(default_factory=STTConfig)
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
    webrtc: WebRTCConfig = field(default_factory=WebRTCConfig)


def _load_dataclass(cls, data: Dict[str, Any]):
    return cls(**data) if data else cls()


def load_config(path: Path) -> Config:
    if not path.exists():
        return Config()

    with path.open("r", encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}

    return Config(
        audio=_load_dataclass(AudioConfig, raw.get("audio", {})),
        stt=_load_dataclass(STTConfig, raw.get("stt", {})),
        deepgram=_load_dataclass(DeepgramConfig, raw.get("deepgram", {})),
        tts=_load_dataclass(TTSConfig, raw.get("tts", {})),
        piper=_load_dataclass(PiperConfig, raw.get("piper", {})),
        llm=_load_dataclass(LLMConfig, raw.get("llm", {})),
        openai=_load_dataclass(OpenAIConfig, raw.get("openai", {})),
        modes=_load_dataclass(ModesConfig, raw.get("modes", {})),
        privacy=_load_dataclass(PrivacyConfig, raw.get("privacy", {})),
        social=_load_dataclass(SocialConfig, raw.get("social", {})),
        camera=_load_dataclass(CameraConfig, raw.get("camera", {})),
        screen=_load_dataclass(ScreenConfig, raw.get("screen", {})),
        permissions=_load_dataclass(PermissionsConfig, raw.get("permissions", {})),
        vad=_load_dataclass(VADConfig, raw.get("vad", {})),
        hotkey=_load_dataclass(HotkeyConfig, raw.get("hotkey", {})),
        apps=_load_dataclass(AppMappings, raw.get("apps", {})),
        webrtc=_load_dataclass(WebRTCConfig, raw.get("webrtc", {})),
    )
