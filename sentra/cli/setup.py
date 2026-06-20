"""Setup wizard, provider configuration, model downloads, and health checks.

All Sentra runtime state lives under ``~/.sentra/``:
  config.json   active configuration (managed by the CLI, never edited by hand)
  models/       downloaded listening/voice models
  logs/         audit log
"""
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tarfile
import tempfile
from dataclasses import asdict
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import requests
from rich.console import Console
from rich.progress import (
    BarColumn,
    DownloadColumn,
    Progress,
    TaskProgressColumn,
    TimeRemainingColumn,
    TransferSpeedColumn,
)
from rich.table import Table

from sentra.cli import ui
from sentra.core.config import CONFIG_PATH, SENTRA_DIR, Config

console = Console()

# ~/.sentra/ is the home for all Sentra runtime data. CONFIG_PATH (config.json)
# is the single auto-managed store — the user never edits it by hand.
MODELS_DIR = SENTRA_DIR / "models"
LOGS_DIR = SENTRA_DIR / "logs"

_PARAKEET_DIR_NAME = "sherpa-onnx-nemo-parakeet_tdt_ctc_110m-en-36000-int8"
_PARAKEET_TARBALL = f"{_PARAKEET_DIR_NAME}.tar.bz2"
_PARAKEET_URL = (
    "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/"
    + _PARAKEET_TARBALL
)

# (value, label) lists drive the arrow-key menus. Values stay technical; labels
# are written for a non-technical user.
_LLM_CHOICES = [
    ("openai", "Cloud — smartest (recommended)"),
    ("llama_cpp", "Offline — advanced (local model file)"),
]
_OPENAI_MODEL_CHOICES = [
    ("gpt-4o-mini", "gpt-4o-mini — fast & affordable (recommended)"),
    ("gpt-4o", "gpt-4o — most capable"),
    ("gpt-4.1-mini", "gpt-4.1-mini — fast"),
    ("gpt-4.1", "gpt-4.1 — capable"),
]
_STT_CHOICES = [
    ("parakeet", "Offline — fastest (recommended)"),
    ("whisper", "Offline — flexible"),
    ("deepgram", "Cloud — lowest latency (needs key)"),
]
_WHISPER_SIZE_CHOICES = [
    ("base", "Base — balanced (recommended)"),
    ("tiny", "Tiny — fastest, least accurate"),
    ("small", "Small — more accurate"),
    ("medium", "Medium — slower, accurate"),
    ("large-v3", "Large — most accurate, slowest"),
]
_VOICE_CHOICES = [
    ("en_US-amy-medium", "Amy — US English, warm (recommended)"),
    ("en_US-ryan-high", "Ryan — US English, male"),
    ("en_US-lessac-medium", "Lessac — US English, neutral"),
    ("en_GB-alan-medium", "Alan — British English, male"),
]


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def ensure_config() -> Path:
    """Return the active config path, seeding + running wizard on first launch."""
    _ensure_sentra_dirs()
    if not CONFIG_PATH.exists():
        _seed_config()
        run_wizard()
    return CONFIG_PATH


def run_wizard() -> None:
    """First-run wizard: key + listening + AI + voice, in one guided flow."""
    console.print("  [bold cyan]Setup[/bold cyan] [dim]— a few quick choices.[/dim]\n")
    cfg = _load_cfg()

    _configure_openai_key(cfg)
    _configure_stt_into(cfg)
    _configure_llm_into(cfg)
    _configure_tts_into(cfg)

    _save_config(cfg)
    console.print("\n  [green]✓ All set.[/green]\n")

    if cfg.get("stt", {}).get("provider") == "parakeet":
        _maybe_download_parakeet()


def configure_llm() -> None:
    """Standalone: choose how Sentra thinks (model + API key)."""
    cfg = _load_cfg()
    _configure_openai_key(cfg)
    _configure_llm_into(cfg)
    _save_config(cfg)
    console.print("\n  [green]✓ Saved.[/green]\n")


def configure_stt() -> None:
    """Standalone: choose how Sentra hears you, downloading if needed."""
    cfg = _load_cfg()
    _configure_stt_into(cfg)
    _save_config(cfg)
    console.print("\n  [green]✓ Saved.[/green]\n")
    if cfg.get("stt", {}).get("provider") == "parakeet":
        _maybe_download_parakeet()


def configure_tts() -> None:
    """Standalone: choose how Sentra sounds, downloading if needed."""
    cfg = _load_cfg()
    _configure_tts_into(cfg)
    _save_config(cfg)
    console.print("\n  [green]✓ Saved.[/green]\n")


def status_summary() -> Dict[str, Tuple[str, bool]]:
    """Per-subsystem status for the menu header: label -> (description, ready?)."""
    cfg = _load_cfg()
    stt = cfg.get("stt", {}).get("provider", "whisper")
    llm_model = cfg.get("openai", {}).get("model", "gpt-4o-mini")
    llm_provider = cfg.get("llm", {}).get("provider", "openai")
    voice = cfg.get("piper", {}).get("voice", "en_US-amy-medium")

    key = cfg.get("openai", {}).get("api_key", "") or os.getenv("OPENAI_API_KEY", "")
    key_ok = bool(key) and not key.startswith("<")

    llm_desc = f"{llm_provider} · {llm_model}" if llm_provider == "openai" else llm_provider
    voice_ready = _piper_up(cfg) or (MODELS_DIR / "piper" / f"{voice}.onnx").exists()
    return {
        "AI": (llm_desc, key_ok or llm_provider != "openai"),
        "Listening": (stt, _stt_ready(stt, cfg)),
        "Voice": (voice, voice_ready),
    }


def doctor() -> None:
    """Run a health check and print a diagnostic table."""
    console.print("  [bold cyan]Health check[/bold cyan]\n")
    cfg = _load_cfg()

    table = Table(show_header=True, header_style="bold", border_style="dim", pad_edge=False)
    table.add_column("Check")
    table.add_column("", justify="center")
    table.add_column("Detail", style="dim")

    def row(name: str, ok: bool, detail: str) -> None:
        mark = "[green]✓[/green]" if ok else "[yellow]✗[/yellow]"
        table.add_row(name, mark, detail)

    # Settings
    row("Settings", CONFIG_PATH.exists(), "saved")

    # OpenAI key
    key = cfg.get("openai", {}).get("api_key", "") or os.getenv("OPENAI_API_KEY", "")
    key_ok = bool(key) and not key.startswith("<")
    row("AI key", key_ok, "set" if key_ok else "missing — run Configure AI")

    # STT
    stt = cfg.get("stt", {}).get("provider", "whisper")
    if stt == "parakeet":
        engine_ok = _module_available("sherpa_onnx")
        model_ok = _parakeet_present(cfg)
        detail = "ready" if (engine_ok and model_ok) else (
            "model not downloaded" if engine_ok else "engine missing — Download models will fix it")
        row("Listening (offline)", engine_ok and model_ok, detail)
    elif stt == "deepgram":
        dg = cfg.get("deepgram", {}).get("api_key", "")
        ok = bool(dg) and not dg.startswith("<")
        row("Listening (cloud)", ok, "key set" if ok else "missing Deepgram key")
    else:
        row("Listening (offline)", True, f"whisper {cfg.get('whisper', {}).get('model_size', 'base')} (auto-downloads)")

    # Voice / Piper
    up = _piper_up(cfg)
    voice = cfg.get("piper", {}).get("voice", "en_US-amy-medium")
    voice_ready = (MODELS_DIR / "piper" / f"{voice}.onnx").exists()
    row("Voice", up or voice_ready,
        "running" if up else "ready (auto-starts)" if voice_ready else "missing — run Download models")

    # Dependencies
    row("Desktop control", _module_available("pyautogui"), "mouse, keyboard, apps")
    row("Screen capture", _module_available("mss"), "see your screen")

    console.print(table)
    console.print()


def download_parakeet() -> None:
    """Download and extract the Parakeet TDT CTC 0.11B model with a progress bar."""
    model_dir = MODELS_DIR / _PARAKEET_DIR_NAME
    model_dir.mkdir(parents=True, exist_ok=True)

    console.print(f"\n  Downloading [cyan]{_PARAKEET_TARBALL}[/cyan] ...")

    with Progress(
        "  [progress.description]{task.description}",
        BarColumn(),
        DownloadColumn(),
        TransferSpeedColumn(),
        TaskProgressColumn(),
        TimeRemainingColumn(),
        console=console,
    ) as progress:
        try:
            response = requests.get(_PARAKEET_URL, stream=True, timeout=60)
            response.raise_for_status()
        except requests.RequestException as exc:
            console.print(f"  [red]Download failed: {exc}[/red]")
            console.print(f"  Download manually:\n  {_PARAKEET_URL}")
            return

        total = int(response.headers.get("content-length", 0))
        task = progress.add_task("Downloading", total=total or None)

        with tempfile.NamedTemporaryFile(suffix=".tar.bz2", delete=False) as tmp:
            tmp_path = Path(tmp.name)
            for chunk in response.iter_content(chunk_size=65536):
                if chunk:
                    tmp.write(chunk)
                    progress.advance(task, len(chunk))

    console.print("  Extracting...")
    with tarfile.open(tmp_path, "r:bz2") as tar:
        tar.extractall(path=MODELS_DIR)
    tmp_path.unlink(missing_ok=True)

    console.print(f"  [green]✓ Model extracted to[/green] {model_dir}")
    _patch_parakeet_model_dir(model_dir)


def download_piper_voice(voice: Optional[str] = None) -> None:
    """Download a voice into ~/.sentra/models/piper (started automatically later)."""
    if voice is None:
        voice = ui.select("Which voice?", _VOICE_CHOICES, default="en_US-amy-medium")
        if voice is None:
            return
    target = MODELS_DIR / "piper"
    target.mkdir(parents=True, exist_ok=True)
    console.print(f"\n  Downloading voice [cyan]{voice}[/cyan]…")
    try:
        subprocess.run(
            [sys.executable, "-m", "piper.download_voices", voice, "--download-dir", str(target)],
            check=True,
        )
    except Exception as exc:
        console.print(f"  [red]Download failed: {exc}[/red]")
        return
    console.print("  [green]✓ Voice ready.[/green] Sentra will start it for you.")
    cfg = _load_cfg()
    cfg.setdefault("piper", {})["voice"] = voice
    _save_config(cfg)


def reset_settings() -> None:
    """Restore all settings to their defaults (the user never edits files by hand)."""
    if not ui.confirm("Reset all settings to defaults?", default=False):
        console.print("  [dim]Cancelled.[/dim]")
        return
    _seed_config()
    console.print("  [green]✓ Reset.[/green] Run the Setup wizard to configure again.")


# ---------------------------------------------------------------------------
# Section configurators (operate on a cfg dict in place)
# ---------------------------------------------------------------------------

def _configure_openai_key(cfg: Dict[str, Any]) -> None:
    existing = cfg.get("openai", {}).get("api_key", "")
    has_key = bool(existing) and not existing.startswith("<")
    hint = "Enter to keep current" if has_key else "leave blank to use OPENAI_API_KEY"
    key = ui.password(f"OpenAI API key ({hint}):")
    if key:
        cfg.setdefault("openai", {})["api_key"] = key


def _configure_llm_into(cfg: Dict[str, Any]) -> None:
    current = cfg.get("llm", {}).get("provider", "openai")
    provider = ui.select("How should Sentra think?", _LLM_CHOICES, default=current)
    if provider is None:
        return
    cfg.setdefault("llm", {})["provider"] = provider

    if provider == "openai":
        model = ui.select(
            "Choose the model:", _OPENAI_MODEL_CHOICES,
            default=cfg.get("openai", {}).get("model", "gpt-4o-mini"),
        )
        if model:
            cfg.setdefault("openai", {})["model"] = model
    else:
        path = ui.text("Path to your local model file (.gguf):",
                       default=cfg.get("llm", {}).get("llama_cpp_model_path", ""))
        if path:
            cfg.setdefault("llm", {})["llama_cpp_model_path"] = path


def _configure_stt_into(cfg: Dict[str, Any]) -> None:
    current = cfg.get("stt", {}).get("provider", "parakeet")
    provider = ui.select("How should Sentra hear you?", _STT_CHOICES, default=current)
    if provider is None:
        return
    cfg.setdefault("stt", {})["provider"] = provider

    if provider == "whisper":
        size = ui.select("Accuracy vs. speed:", _WHISPER_SIZE_CHOICES,
                         default=cfg.get("whisper", {}).get("model_size", "base"))
        if size:
            cfg.setdefault("whisper", {})["model_size"] = size
    elif provider == "deepgram":
        dg_key = ui.password("Deepgram API key:")
        if dg_key:
            cfg.setdefault("deepgram", {})["api_key"] = dg_key


def _configure_tts_into(cfg: Dict[str, Any]) -> None:
    current = cfg.get("piper", {}).get("voice", "en_US-amy-medium")
    voice = ui.select("How should Sentra sound?", _VOICE_CHOICES, default=current)
    if voice is None:
        return
    cfg.setdefault("piper", {})["voice"] = voice
    cfg["piper"].setdefault("server_url", "http://localhost:5002")
    if not (MODELS_DIR / "piper" / f"{voice}.onnx").exists():
        if ui.confirm("Download this voice now?", default=True):
            download_piper_voice(voice)


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _ensure_sentra_dirs() -> None:
    SENTRA_DIR.mkdir(exist_ok=True)
    MODELS_DIR.mkdir(exist_ok=True)
    LOGS_DIR.mkdir(exist_ok=True)


def _seed_config() -> None:
    """Write a fresh default config (from dataclass defaults) into the JSON store."""
    _save_config(asdict(Config()))


def _load_cfg() -> Dict[str, Any]:
    if not CONFIG_PATH.exists():
        _ensure_sentra_dirs()
        _seed_config()
    try:
        with CONFIG_PATH.open("r", encoding="utf-8") as f:
            return json.load(f) or {}
    except (json.JSONDecodeError, OSError):
        return asdict(Config())


def _save_config(cfg: Dict[str, Any]) -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with CONFIG_PATH.open("w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)


def _module_available(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except Exception:
        return False


def _parakeet_present(cfg: Dict[str, Any]) -> bool:
    raw = cfg.get("parakeet", {}).get("model_dir", "")
    if raw:
        d = Path(raw)
        if (d / "model.int8.onnx").exists():
            return True
    return (MODELS_DIR / _PARAKEET_DIR_NAME / "model.int8.onnx").exists()


def _stt_ready(provider: str, cfg: Dict[str, Any]) -> bool:
    if provider == "parakeet":
        return _parakeet_present(cfg) and _module_available("sherpa_onnx")
    if provider == "deepgram":
        dg = cfg.get("deepgram", {}).get("api_key", "")
        return bool(dg) and not dg.startswith("<")
    return True  # whisper auto-downloads


def _piper_up(cfg: Dict[str, Any]) -> bool:
    url = cfg.get("piper", {}).get("server_url", "http://localhost:5002")
    try:
        requests.get(url, timeout=1.5)
        return True
    except requests.RequestException:
        return False


def _maybe_download_parakeet() -> None:
    model_dir = MODELS_DIR / _PARAKEET_DIR_NAME
    if (model_dir / "model.int8.onnx").exists():
        _patch_parakeet_model_dir(model_dir)
        return
    if ui.confirm("Download the offline listening model now (~250 MB)?", default=True):
        download_parakeet()
    else:
        console.print("  [yellow]Skipped.[/yellow] Use Download models when you're ready.")


def _patch_parakeet_model_dir(model_dir: Path) -> None:
    """Write absolute model_dir into config so it works from any cwd."""
    cfg = _load_cfg()
    cfg.setdefault("parakeet", {})["model_dir"] = str(model_dir)
    _save_config(cfg)
