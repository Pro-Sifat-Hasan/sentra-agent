"""Sentra CLI entry point — `sentra` command."""
from __future__ import annotations

import sys
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.prompt import IntPrompt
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
  Intelligent Desktop Voice Assistant\
"""

_MENU = [
    ("1", "🎙️", "Start / New session", "launch a fresh voice conversation"),
    ("2", "🧙", "Setup Wizard", "configure everything, step by step"),
    ("3", "🧠", "Configure AI", "choose how smart/fast replies should be"),
    ("4", "👂", "Configure Listening", "choose how Sentra hears you"),
    ("5", "🗣️", "Configure Voice", "choose how Sentra sounds"),
    ("6", "⬇️", "Download models", "grab the offline voice/listening models"),
    ("7", "🩺", "Doctor", "check that everything is ready"),
    ("8", "♻️", "Reset settings", "start fresh"),
    ("0", "✖", "Exit", ""),
]


def _version() -> str:
    try:
        from importlib.metadata import version
        return version("sentra")
    except Exception:
        return "dev"


def _print_banner() -> None:
    console.print(
        Panel(
            Text(_BANNER, style="bold cyan"),
            subtitle=f"[dim]v{_version()}[/dim]",
            border_style="cyan",
            padding=(0, 2),
        )
    )


def _print_status() -> None:
    """Render the live status of LLM / STT / TTS under the banner."""
    try:
        from sentra.cli.setup import status_summary
        summary = status_summary()
    except Exception:
        return

    table = Table.grid(padding=(0, 2))
    table.add_column(style="bold cyan", justify="right")
    table.add_column()
    for label, value in summary.items():
        ok = "no key" not in value and "needs setup" not in value and "not started" not in value
        style = "green" if ok else "yellow"
        table.add_row(label, f"[{style}]{value}[/{style}]")
    console.print(Panel(table, title="[dim]Current setup[/dim]", border_style="dim", padding=(0, 1)))
    console.print()


def _print_menu() -> None:
    console.print("  [bold]What would you like to do?[/bold]\n")
    for key, icon, title, desc in _MENU:
        line = f"  [bold cyan][{key}][/bold cyan]  {icon}  [bold]{title}[/bold]"
        if desc:
            line += f"  [dim]— {desc}[/dim]"
        console.print(line)
    console.print()


def _download_menu() -> None:
    from sentra.cli.setup import download_parakeet, download_piper_voice
    console.print("  [bold]Download which model?[/bold]\n")
    console.print("  [bold cyan][1][/bold cyan]  Parakeet STT model (~250 MB)")
    console.print("  [bold cyan][2][/bold cyan]  Piper TTS voice")
    console.print("  [bold cyan][0][/bold cyan]  Back\n")
    try:
        choice = IntPrompt.ask("  Choose", default=1)
    except (KeyboardInterrupt, EOFError):
        return
    if choice == 1:
        download_parakeet()
    elif choice == 2:
        download_piper_voice()


def _force_utf8() -> None:
    """Avoid UnicodeEncodeError for emojis/glyphs on legacy Windows consoles."""
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")  # type: ignore[attr-defined]
        except Exception:
            pass


def main() -> None:
    _force_utf8()
    _print_banner()

    # First-run: seed config and run wizard if ~/.sentra/config.yaml is absent
    from sentra.cli.setup import ensure_config
    config_path: Path = ensure_config()

    while True:
        _print_status()
        _print_menu()
        try:
            choice = IntPrompt.ask("  Choose", default=1)
        except (KeyboardInterrupt, EOFError):
            console.print("\n  [dim]Goodbye.[/dim]\n")
            sys.exit(0)

        console.print()

        if choice == 1:
            from sentra.cli.runner import launch_webrtc
            try:
                launch_webrtc(config_path)
            except KeyboardInterrupt:
                console.print("\n  [dim]Server stopped.[/dim]\n")

        elif choice == 2:
            from sentra.cli.setup import run_wizard
            run_wizard()

        elif choice == 3:
            from sentra.cli.setup import configure_llm
            configure_llm()

        elif choice == 4:
            from sentra.cli.setup import configure_stt
            configure_stt()

        elif choice == 5:
            from sentra.cli.setup import configure_tts
            configure_tts()

        elif choice == 6:
            _download_menu()

        elif choice == 7:
            from sentra.cli.setup import doctor
            doctor()

        elif choice == 8:
            from sentra.cli.setup import reset_settings
            reset_settings()

        elif choice == 0:
            console.print("  [dim]Goodbye.[/dim]\n")
            sys.exit(0)

        else:
            console.print("  [red]Invalid choice.[/red]\n")
