"""Sentra CLI entry point — `sentra` command."""
from __future__ import annotations

import sys
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

console = Console()

_BANNER = """\
  ███████╗███████╗███╗   ██╗████████╗██████╗  █████╗
  ██╔════╝██╔════╝████╗  ██║╚══██╔══╝██╔══██╗██╔══██╗
  ███████╗█████╗  ██╔██╗ ██║   ██║   ██████╔╝███████║
  ╚════██║██╔══╝  ██║╚██╗██║   ██║   ██╔══██╗██╔══██║
  ███████║███████╗██║ ╚████║   ██║   ██║  ██║██║  ██║
  ╚══════╝╚══════╝╚═╝  ╚═══╝   ╚═╝   ╚═╝  ╚═╝╚═╝  ╚═╝
  Desktop Voice Assistant\
"""

# (value, label, description) — value drives dispatch, label + description show.
_MENU = [
    ("start", "Start session", "Talk to Sentra now"),
    ("wizard", "Setup wizard", "Set everything up, guided"),
    ("ai", "Configure AI", "How Sentra thinks"),
    ("listening", "Configure listening", "How Sentra hears you"),
    ("voice", "Configure voice", "How Sentra sounds"),
    ("download", "Download models", "Get the offline models"),
    ("doctor", "Doctor", "Check it's all ready"),
    ("reset", "Reset settings", "Back to defaults"),
    ("exit", "Exit", "Quit Sentra"),
]


def _version() -> str:
    try:
        from importlib.metadata import version
        return version("sentra")
    except Exception:
        return "dev"


def _force_utf8() -> None:
    """Avoid UnicodeEncodeError for arrows/glyphs on legacy Windows consoles."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        except Exception:
            pass


def _print_header() -> None:
    console.clear()
    console.print(
        Panel(
            Text(_BANNER, style="bold cyan"),
            subtitle=f"[dim]v{_version()}[/dim]",
            border_style="cyan",
            padding=(0, 2),
        )
    )
    _print_status()


def _print_status() -> None:
    try:
        from sentra.cli.setup import status_summary
        summary = status_summary()
    except Exception:
        return
    grid = Table.grid(padding=(0, 2))
    grid.add_column(style="bold cyan", justify="right")
    grid.add_column()
    grid.add_column()
    for label, (value, ready) in summary.items():
        dot = "[green]● ready[/green]" if ready else "[yellow]○ not set up[/yellow]"
        grid.add_row(label, value, dot)
    console.print(Panel(grid, title="[dim]Current setup[/dim]", border_style="cyan", padding=(0, 1)))


def _dispatch(action: str, config_path: Path) -> None:
    if action == "start":
        from sentra.cli.runner import launch_webrtc
        try:
            launch_webrtc(config_path)
        except KeyboardInterrupt:
            console.print("\n  [dim]Session ended.[/dim]")
    elif action == "wizard":
        from sentra.cli.setup import run_wizard
        run_wizard()
    elif action == "ai":
        from sentra.cli.setup import configure_llm
        configure_llm()
    elif action == "listening":
        from sentra.cli.setup import configure_stt
        configure_stt()
    elif action == "voice":
        from sentra.cli.setup import configure_tts
        configure_tts()
    elif action == "download":
        _download_menu()
    elif action == "doctor":
        from sentra.cli.setup import doctor
        doctor()
    elif action == "reset":
        from sentra.cli.setup import reset_settings
        reset_settings()


def _download_menu() -> None:
    from sentra.cli import ui
    from sentra.cli.setup import download_parakeet, download_piper_voice
    choice = ui.select(
        "What would you like to download?",
        [
            ("parakeet", "Offline listening model (~250 MB)"),
            ("voice", "A voice for Sentra"),
            ("back", "Back"),
        ],
        default="parakeet",
    )
    if choice == "parakeet":
        download_parakeet()
    elif choice == "voice":
        download_piper_voice()


def main() -> None:
    _force_utf8()

    from sentra.cli import ui
    from sentra.cli.setup import ensure_config
    config_path: Path = ensure_config()

    while True:
        _print_header()
        console.print()
        console.print(
            Panel(
                "[bold cyan]What would you like to do?[/bold cyan]",
                border_style="cyan",
                padding=(0, 2),
                expand=False,
            )
        )
        action = ui.select("", _MENU, default="start")

        if action in (None, "exit"):
            console.print("\n  [dim]Goodbye.[/dim]\n")
            return

        console.print()
        _dispatch(action, config_path)

        if action != "start":
            ui.pause()
