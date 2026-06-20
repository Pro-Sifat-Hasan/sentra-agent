"""WebRTC runner — starts the TTS backend and the voice agent as managed
subprocesses, then shuts them down cleanly on Ctrl+C.

Both the agent (pipecat/uvicorn) and the Piper TTS server run as child
processes in their *own* process group, so a console Ctrl+C reaches only this
launcher. We then terminate the children ourselves — no waiting on uvicorn's
slow graceful shutdown, so nothing hangs and the TTS server never lingers.
"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
import webbrowser
from pathlib import Path
from typing import List, Optional
from urllib.parse import urlparse

import requests
from rich.console import Console

console = Console()

_HOST = "localhost"
_PORT = 7860

# Start children detached from this console's Ctrl+C so we control their
# lifetime explicitly: a new process group on Windows, a new session on POSIX.
if sys.platform == "win32":
    _CREATIONFLAGS = subprocess.CREATE_NEW_PROCESS_GROUP
    _START_NEW_SESSION = False
else:
    _CREATIONFLAGS = 0
    _START_NEW_SESSION = True


def launch_webrtc(config_path: Path) -> None:
    """Start the TTS backend + voice agent and run until Ctrl+C, then clean up."""
    os.environ["SENTRA_CONFIG_PATH"] = str(config_path)
    os.environ["SENTRA_LOGS_DIR"] = str(Path.home() / ".sentra" / "logs" / "audit.jsonl")

    piper_proc: Optional[subprocess.Popen[bytes]] = None
    agent_proc: Optional[subprocess.Popen[bytes]] = None
    client_url = f"http://{_HOST}:{_PORT}/client"

    try:
        piper_proc = _ensure_piper_server(config_path)
        agent_proc = _start_agent()

        console.print(
            f"\n  [bold green]Sentra is starting a session...[/bold green]\n"
            f"  Web UI: [cyan]{client_url}[/cyan]\n"
            f"  [dim]Your browser will open automatically. Start talking.[/dim]\n"
            f"  [dim]Press Ctrl+C to end the session.[/dim]\n"
        )
        _open_browser_when_ready(client_url)

        # Poll instead of .wait() so Ctrl+C interrupts promptly on every platform.
        while agent_proc.poll() is None:
            time.sleep(0.3)
    except KeyboardInterrupt:
        console.print("\n  [dim]Ending session...[/dim]")
    finally:
        _stop_process(agent_proc)
        _stop_process(piper_proc)
        console.print("  [green]✓ Session ended.[/green] Everything was shut down.")


# ---------------------------------------------------------------------------
# Agent (pipecat) subprocess
# ---------------------------------------------------------------------------

def _start_agent() -> subprocess.Popen[bytes]:
    cmd: List[str] = [
        sys.executable, "-m", "sentra.agent.pipeline",
        "-t", "webrtc", "--host", _HOST, "--port", str(_PORT),
    ]
    return subprocess.Popen(
        cmd, creationflags=_CREATIONFLAGS, start_new_session=_START_NEW_SESSION
    )


# ---------------------------------------------------------------------------
# Piper TTS server subprocess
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
            f"  [yellow]⚠ Voice '{voice}' not found.[/yellow] Voice replies will be unavailable.\n"
            "  [dim]Use Download models to fix this.[/dim]"
        )
        return None

    port = urlparse(url).port or 5002
    console.print(f"  [dim]Starting TTS server (voice: {voice})...[/dim]")
    try:
        proc: subprocess.Popen[bytes] = subprocess.Popen(
            [sys.executable, "-m", "piper.http_server", "--model", str(model), "--port", str(port)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=_CREATIONFLAGS,
            start_new_session=_START_NEW_SESSION,
        )
    except Exception as exc:
        console.print(f"  [yellow]⚠ Could not start TTS server: {exc}[/yellow]")
        return None

    if _wait_until_up(url, timeout=20.0):
        console.print("  [green]✓ TTS server ready.[/green]")
    else:
        console.print("  [yellow]⚠ TTS server did not respond in time.[/yellow]")
    return proc


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _open_browser_when_ready(client_url: str) -> None:
    def _worker() -> None:
        if _wait_until_up(client_url, timeout=30.0):
            webbrowser.open(client_url)
    threading.Thread(target=_worker, daemon=True).start()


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
    """Terminate a child quickly, escalating to kill if it doesn't go down."""
    if proc is None or proc.poll() is not None:
        return
    try:
        proc.terminate()
        proc.wait(timeout=5)
    except Exception:
        try:
            proc.kill()
            proc.wait(timeout=3)
        except Exception:
            pass
