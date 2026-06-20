"""WebRTC runner — auto-starts the TTS backend, then launches pipecat's server."""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse

import requests
from rich.console import Console

console = Console()

_HOST = "localhost"
_PORT = 7860


def launch_webrtc(config_path: Path) -> None:
    """Start the Sentra WebRTC voice agent end-to-end.

    Everything that used to be a manual terminal command now happens here:
    the Piper TTS server is started in the background, the browser is opened,
    and pipecat's runner takes over the event loop until Ctrl+C.
    """
    # Communicate paths to pipeline.py via env vars.
    os.environ["SENTRA_CONFIG_PATH"] = str(config_path)
    os.environ["SENTRA_LOGS_DIR"] = str(Path.home() / ".sentra" / "logs" / "audit.jsonl")

    piper_proc = _ensure_piper_server(config_path)

    # pipecat checks sys.modules["__main__"] for a `bot` attribute.
    from sentra.agent.pipeline import bot as _bot
    sys.modules["__main__"].bot = _bot  # type: ignore[attr-defined]

    # Replace sys.argv so pipecat's argparse gets the right flags.
    sys.argv = ["sentra", "-t", "webrtc", "--host", _HOST, "--port", str(_PORT)]

    url = f"http://{_HOST}:{_PORT}/client"

    def _open() -> None:
        time.sleep(2)
        webbrowser.open(url)

    threading.Thread(target=_open, daemon=True).start()

    console.print(
        f"\n  [bold green]Sentra is starting a new session...[/bold green]\n"
        f"  Web UI: [cyan]{url}[/cyan]\n"
        f"  [dim]Your browser will open automatically. Start talking.[/dim]\n"
        f"  [dim]Press Ctrl+C to end the session.[/dim]\n"
    )

    try:
        from pipecat.runner.run import main as _runner_main
        _runner_main()
    finally:
        _stop_process(piper_proc)


# ---------------------------------------------------------------------------
# Piper TTS server lifecycle
# ---------------------------------------------------------------------------

def _ensure_piper_server(config_path: Path) -> Optional[subprocess.Popen[bytes]]:
    """Start the Piper HTTP server in the background if it isn't already up."""
    from sentra.core.config import load_config

    config = load_config(config_path)
    url = config.piper.server_url
    voice = config.piper.voice

    if _server_up(url):
        console.print("  [green]✓ TTS server already running.[/green]")
        return None

    model = _find_voice_model(voice)
    if not model:
        console.print(
            f"  [yellow]⚠ Piper voice '{voice}' not found.[/yellow] "
            "Voice replies will be unavailable.\n"
            "  [dim]Use the menu → Download models → Piper voice to fix this.[/dim]"
        )
        return None

    port = urlparse(url).port or 5002
    console.print(f"  [dim]Starting TTS server (voice: {voice})...[/dim]")
    try:
        proc: subprocess.Popen[bytes] = subprocess.Popen(
            [sys.executable, "-m", "piper.http_server", "--model", str(model), "--port", str(port)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except Exception as exc:
        console.print(f"  [yellow]⚠ Could not start TTS server: {exc}[/yellow]")
        return None

    if _wait_until_up(url, timeout=20.0):
        console.print("  [green]✓ TTS server ready.[/green]")
    else:
        console.print("  [yellow]⚠ TTS server did not respond in time.[/yellow]")
    return proc


def _find_voice_model(voice: str) -> Optional[Path]:
    candidate = Path.home() / ".sentra" / "models" / "piper" / f"{voice}.onnx"
    return candidate if candidate.exists() else None


def _server_up(url: str) -> bool:
    try:
        requests.get(url, timeout=1.5)
        return True
    except requests.RequestException:
        return False


def _wait_until_up(url: str, timeout: float) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if _server_up(url):
            return True
        time.sleep(0.5)
    return False


def _stop_process(proc: Optional[subprocess.Popen[bytes]]) -> None:
    if proc is None:
        return
    try:
        proc.terminate()
        proc.wait(timeout=5)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass
