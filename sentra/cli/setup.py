"""First-run setup wizard and Parakeet model downloader."""
from __future__ import annotations

import importlib.resources
import shutil
import tarfile
import tempfile
from pathlib import Path
from typing import Optional

import requests
import yaml
from rich.console import Console
from rich.progress import (
    BarColumn,
    DownloadColumn,
    Progress,
    TaskProgressColumn,
    TimeRemainingColumn,
    TransferSpeedColumn,
)
from rich.prompt import Confirm, Prompt

console = Console()

# ~/.sentra/ is the home for all Sentra runtime data
SENTRA_DIR = Path.home() / ".sentra"
CONFIG_PATH = SENTRA_DIR / "config.yaml"
MODELS_DIR = SENTRA_DIR / "models"
LOGS_DIR = SENTRA_DIR / "logs"

_PARAKEET_DIR_NAME = "sherpa-onnx-nemo-parakeet_tdt_ctc_110m-en-36000-int8"
_PARAKEET_TARBALL = f"{_PARAKEET_DIR_NAME}.tar.bz2"
_PARAKEET_URL = (
    "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/"
    + _PARAKEET_TARBALL
)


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
    """Interactive wizard: patches essential settings into ~/.sentra/config.yaml."""
    console.print("\n[bold cyan]Sentra Setup Wizard[/bold cyan]\n")

    with CONFIG_PATH.open("r", encoding="utf-8") as f:
        cfg: dict = yaml.safe_load(f) or {}

    # OpenAI API key
    key = Prompt.ask(
        "  [yellow]OpenAI API key[/yellow] (leave blank to set via OPENAI_API_KEY env var)",
        default="",
        password=True,
    )
    if key:
        cfg.setdefault("openai", {})["api_key"] = key

    # STT provider
    console.print()
    console.print("  [yellow]STT Provider[/yellow]")
    console.print("    [bold cyan]parakeet[/bold cyan]  — local, offline, fastest (recommended)")
    console.print("    [dim cyan]whisper[/dim cyan]   — local, offline")
    console.print("    [dim cyan]deepgram[/dim cyan]  — cloud, lowest latency (needs API key)")
    provider = Prompt.ask(
        "  Choose",
        choices=["parakeet", "whisper", "deepgram"],
        default="parakeet",
    )
    cfg.setdefault("stt", {})["provider"] = provider

    if provider == "deepgram":
        dg_key = Prompt.ask("  [yellow]Deepgram API key[/yellow]", default="")
        if dg_key:
            cfg.setdefault("deepgram", {})["api_key"] = dg_key

    _save_config(cfg)
    console.print(f"\n  [green]✓ Config saved to[/green] {CONFIG_PATH}\n")

    if provider == "parakeet":
        _maybe_download_parakeet()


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


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _ensure_sentra_dirs() -> None:
    SENTRA_DIR.mkdir(exist_ok=True)
    MODELS_DIR.mkdir(exist_ok=True)
    LOGS_DIR.mkdir(exist_ok=True)


def _seed_config() -> None:
    """Copy the bundled config.example.yaml into ~/.sentra/config.yaml."""
    pkg = importlib.resources.files("sentra.cli")
    src = pkg.joinpath("config.example.yaml")
    with importlib.resources.as_file(src) as p:
        shutil.copy(p, CONFIG_PATH)


def _save_config(cfg: dict) -> None:
    with CONFIG_PATH.open("w", encoding="utf-8") as f:
        yaml.dump(cfg, f, allow_unicode=True, sort_keys=False, default_flow_style=False)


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
    with CONFIG_PATH.open("r", encoding="utf-8") as f:
        cfg: dict = yaml.safe_load(f) or {}
    cfg.setdefault("parakeet", {})["model_dir"] = str(model_dir)
    _save_config(cfg)
