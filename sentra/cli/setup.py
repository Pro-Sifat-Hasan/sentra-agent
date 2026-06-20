"""Setup wizard, provider configuration, model downloads, and health checks.

All Sentra runtime state lives under ``~/.sentra/``:
  config.yaml   active configuration
  models/       downloaded STT/TTS models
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
from typing import Any, Dict, Optional

import requests
from rich.console import Console
from rich.panel import Panel
from rich.progress import (
    BarColumn,
    DownloadColumn,
    Progress,
    TaskProgressColumn,
    TimeRemainingColumn,
    TransferSpeedColumn,
)
from rich.prompt import Confirm, Prompt
from rich.table import Table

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

_OPENAI_MODELS = ["gpt-4o-mini", "gpt-4o", "gpt-4.1-mini", "gpt-4.1"]
_WHISPER_SIZES = ["tiny", "base", "small", "medium", "large-v3"]
_PIPER_VOICES = [
    "en_US-amy-medium",
    "en_US-ryan-high",
    "en_US-lessac-medium",
    "en_GB-alan-medium",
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
    """Full first-run wizard: API keys + STT + LLM + TTS."""
    console.print(Panel("[bold cyan]Sentra Setup Wizard[/bold cyan]", border_style="cyan"))
    cfg = _load_cfg()

    _configure_openai_key(cfg)
    _configure_stt_into(cfg)
    _configure_llm_into(cfg)
    _configure_tts_into(cfg)

    _save_config(cfg)
    console.print(f"\n  [green]✓ Config saved to[/green] {CONFIG_PATH}\n")

    if cfg.get("stt", {}).get("provider") == "parakeet":
        _maybe_download_parakeet()


def configure_llm() -> None:
    """Standalone: choose the LLM provider, model, and API key."""
    cfg = _load_cfg()
    _configure_openai_key(cfg)
    _configure_llm_into(cfg)
    _save_config(cfg)
    console.print(f"\n  [green]✓ LLM settings saved.[/green]\n")


def configure_stt() -> None:
    """Standalone: choose the STT provider and model, downloading if needed."""
    cfg = _load_cfg()
    _configure_stt_into(cfg)
    _save_config(cfg)
    console.print(f"\n  [green]✓ STT settings saved.[/green]\n")
    if cfg.get("stt", {}).get("provider") == "parakeet":
        _maybe_download_parakeet()


def configure_tts() -> None:
    """Standalone: choose the Piper voice and server URL, downloading if needed."""
    cfg = _load_cfg()
    _configure_tts_into(cfg)
    _save_config(cfg)
    console.print(f"\n  [green]✓ TTS settings saved.[/green]\n")


def status_summary() -> Dict[str, str]:
    """Return a short human-readable status for each subsystem (for the menu)."""
    cfg = _load_cfg()
    stt = cfg.get("stt", {}).get("provider", "whisper")
    llm_model = cfg.get("openai", {}).get("model", "gpt-4o-mini")
    llm_provider = cfg.get("llm", {}).get("provider", "openai")
    voice = cfg.get("piper", {}).get("voice", "en_US-amy-medium")

    key = cfg.get("openai", {}).get("api_key", "") or os.getenv("OPENAI_API_KEY", "")
    key_ok = bool(key) and not key.startswith("<")

    llm = f"{llm_provider} · {llm_model}" if llm_provider == "openai" else llm_provider
    return {
        "AI": f"{llm}  ({'key set' if key_ok else 'no key'})",
        "Listening": f"{stt}  ({'ready' if _stt_ready(stt, cfg) else 'needs setup'})",
        "Voice": f"{voice}  ({'ready' if _piper_up(cfg) else 'not started'})",
    }


def doctor() -> None:
    """Run a health check and print a diagnostic table."""
    console.print(Panel("[bold cyan]Sentra Doctor[/bold cyan] — health check", border_style="cyan"))
    cfg = _load_cfg()

    table = Table(show_header=True, header_style="bold")
    table.add_column("Check")
    table.add_column("Status")
    table.add_column("Detail")

    def row(name: str, ok: bool, detail: str) -> None:
        mark = "[green]✓[/green]" if ok else "[red]✗[/red]"
        table.add_row(name, mark, detail)

    # Config
    row("Config file", CONFIG_PATH.exists(), str(CONFIG_PATH))

    # OpenAI key
    key = cfg.get("openai", {}).get("api_key", "") or os.getenv("OPENAI_API_KEY", "")
    key_ok = bool(key) and not key.startswith("<")
    row("OpenAI API key", key_ok, "set" if key_ok else "missing — set it in the wizard")

    # STT
    stt = cfg.get("stt", {}).get("provider", "whisper")
    if stt == "parakeet":
        ok = _parakeet_present(cfg)
        row("STT (parakeet)", ok, "model present" if ok else "model not downloaded")
        row("  sherpa-onnx", _module_available("sherpa_onnx"), "uv pip install 'sentra[parakeet]'")
    elif stt == "deepgram":
        dg = cfg.get("deepgram", {}).get("api_key", "")
        ok = bool(dg) and not dg.startswith("<")
        row("STT (deepgram)", ok, "key set" if ok else "missing Deepgram key")
    else:
        row("STT (whisper)", True, f"size={cfg.get('whisper', {}).get('model_size', 'base')} (auto-downloads)")

    # TTS / Piper
    up = _piper_up(cfg)
    voice = cfg.get("piper", {}).get("voice", "en_US-amy-medium")
    voice_ready = (MODELS_DIR / "piper" / f"{voice}.onnx").exists()
    row("TTS (piper server)", up or voice_ready,
        cfg.get("piper", {}).get("server_url", "")
        + ("  (running)" if up else "  (auto-starts on launch)" if voice_ready else "  — download the voice first"))

    # Dependencies
    row("pyautogui", _module_available("pyautogui"), "desktop control")
    row("mss", _module_available("mss"), "screen capture")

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
    """Download a Piper voice into ~/.sentra/models/piper using piper.download_voices."""
    voice = voice or Prompt.ask("  Piper voice", choices=_PIPER_VOICES, default="en_US-amy-medium")
    target = MODELS_DIR / "piper"
    target.mkdir(parents=True, exist_ok=True)
    console.print(f"\n  Downloading Piper voice [cyan]{voice}[/cyan] to {target} ...")
    try:
        subprocess.run(
            [sys.executable, "-m", "piper.download_voices", voice, "--download-dir", str(target)],
            check=True,
        )
    except Exception as exc:
        console.print(f"  [red]Download failed: {exc}[/red]")
        return
    onnx = target / f"{voice}.onnx"
    console.print(f"  [green]✓ Voice downloaded.[/green]")
    console.print(
        "  Start the Piper server in a separate terminal:\n"
        f"  [dim]uv run python -m piper.http_server --model \"{onnx}\" --port 5002[/dim]\n"
    )
    cfg = _load_cfg()
    cfg.setdefault("piper", {})["voice"] = voice
    _save_config(cfg)


def reset_settings() -> None:
    """Restore all settings to their defaults (the user never edits files by hand)."""
    if not Confirm.ask("  [yellow]Reset ALL settings to defaults?[/yellow]", default=False):
        console.print("  [dim]Cancelled.[/dim]\n")
        return
    _seed_config()
    console.print("  [green]✓ Settings reset to defaults.[/green] Run the Setup Wizard to reconfigure.\n")


# ---------------------------------------------------------------------------
# Section configurators (operate on a cfg dict in place)
# ---------------------------------------------------------------------------

def _configure_openai_key(cfg: Dict[str, Any]) -> None:
    existing = cfg.get("openai", {}).get("api_key", "")
    has_key = bool(existing) and not existing.startswith("<")
    prompt = "  [yellow]OpenAI API key[/yellow]"
    if has_key:
        prompt += " [dim](press Enter to keep current)[/dim]"
    else:
        prompt += " [dim](or set OPENAI_API_KEY env var)[/dim]"
    key = Prompt.ask(prompt, default="", password=True)
    if key:
        cfg.setdefault("openai", {})["api_key"] = key


def _configure_llm_into(cfg: Dict[str, Any]) -> None:
    console.print("\n  [yellow]LLM Provider[/yellow]")
    console.print("    [bold cyan]openai[/bold cyan]    — cloud, function calling (recommended)")
    console.print("    [dim cyan]llama_cpp[/dim cyan] — local, offline (advanced, needs a GGUF model)")
    provider = Prompt.ask("  Choose", choices=["openai", "llama_cpp"], default="openai")
    cfg.setdefault("llm", {})["provider"] = provider

    if provider == "openai":
        model = Prompt.ask("  OpenAI model", choices=_OPENAI_MODELS, default="gpt-4o-mini")
        cfg.setdefault("openai", {})["model"] = model
    else:
        path = Prompt.ask("  Path to GGUF model file", default=cfg.get("llm", {}).get("llama_cpp_model_path", ""))
        if path:
            cfg.setdefault("llm", {})["llama_cpp_model_path"] = path


def _configure_stt_into(cfg: Dict[str, Any]) -> None:
    console.print("\n  [yellow]STT Provider[/yellow]")
    console.print("    [bold cyan]parakeet[/bold cyan]  — local, offline, fastest (recommended)")
    console.print("    [dim cyan]whisper[/dim cyan]   — local, offline")
    console.print("    [dim cyan]deepgram[/dim cyan]  — cloud, lowest latency (needs API key)")
    provider = Prompt.ask("  Choose", choices=["parakeet", "whisper", "deepgram"], default="parakeet")
    cfg.setdefault("stt", {})["provider"] = provider

    if provider == "whisper":
        size = Prompt.ask("  Whisper model size", choices=_WHISPER_SIZES, default="base")
        cfg.setdefault("whisper", {})["model_size"] = size
    elif provider == "deepgram":
        dg_key = Prompt.ask("  [yellow]Deepgram API key[/yellow]", default="", password=True)
        if dg_key:
            cfg.setdefault("deepgram", {})["api_key"] = dg_key


def _configure_tts_into(cfg: Dict[str, Any]) -> None:
    console.print("\n  [yellow]TTS Voice[/yellow] (Piper, local)")
    voice = Prompt.ask("  Piper voice", choices=_PIPER_VOICES, default=cfg.get("piper", {}).get("voice", "en_US-amy-medium"))
    cfg.setdefault("piper", {})["voice"] = voice
    url = Prompt.ask("  Piper server URL", default=cfg.get("piper", {}).get("server_url", "http://localhost:5002"))
    cfg["piper"]["server_url"] = url
    if Confirm.ask(f"  Download the [cyan]{voice}[/cyan] voice now?", default=False):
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
    if Confirm.ask(
        f"  Download Parakeet model (~250 MB) to [cyan]{model_dir}[/cyan]?",
        default=True,
    ):
        download_parakeet()
    else:
        console.print(
            "  [yellow]Skipped.[/yellow] "
            "Set [bold]parakeet.model_dir[/bold] in config.yaml when ready."
        )


def _patch_parakeet_model_dir(model_dir: Path) -> None:
    """Write absolute model_dir into config so it works from any cwd."""
    cfg = _load_cfg()
    cfg.setdefault("parakeet", {})["model_dir"] = str(model_dir)
    _save_config(cfg)
