"""Sentra CLI entry point — `sentra` command."""
from __future__ import annotations

import sys
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.prompt import IntPrompt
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
    console.print()


def _print_menu() -> None:
    console.print("  [bold]What would you like to do?[/bold]\n")
    console.print("  [bold cyan][1][/bold cyan]  🌐  Start Web UI       — open browser, talk via microphone")
    console.print("  [bold cyan][2][/bold cyan]  ⚙️   Setup Wizard      — configure API keys and providers")
    console.print("  [bold cyan][3][/bold cyan]  ⬇️   Download Parakeet — get the offline STT model (~250 MB)")
    console.print("  [bold cyan][0][/bold cyan]  ✖   Exit\n")


def main() -> None:
    _print_banner()

    # First-run: seed config and run wizard if ~/.sentra/config.yaml is absent
    from sentra.cli.setup import ensure_config
    config_path: Path = ensure_config()

    while True:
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
            from sentra.cli.setup import download_parakeet
            download_parakeet()

        elif choice == 0:
            console.print("  [dim]Goodbye.[/dim]\n")
            sys.exit(0)

        else:
            console.print("  [red]Invalid choice — enter 0, 1, 2, or 3.[/red]\n")
