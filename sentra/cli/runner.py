"""WebRTC runner — injects bot into __main__ and starts pipecat's server."""
from __future__ import annotations

import os
import sys
import threading
import time
import webbrowser
from pathlib import Path

from rich.console import Console

console = Console()

_HOST = "localhost"
_PORT = 7860


def launch_webrtc(config_path: Path) -> None:
    """Start the Sentra WebRTC voice agent.

    Steps:
    1. Set env vars so pipeline.py resolves the right config/log paths.
    2. Inject the ``bot`` coroutine into ``sys.modules['__main__']`` so
       pipecat's runner discovers it (it checks __main__ first).
    3. Patch sys.argv with the correct pipecat runner flags.
    4. Open the browser after a 2-second delay (server needs to start).
    5. Call pipecat's runner_main() — blocks until Ctrl+C.
    """
    # 1 — communicate paths to pipeline.py via env vars
    os.environ["SENTRA_CONFIG_PATH"] = str(config_path)
    os.environ["SENTRA_LOGS_DIR"] = str(
        Path.home() / ".sentra" / "logs" / "audit.jsonl"
    )

    # 2 — pipecat checks sys.modules["__main__"] for a `bot` attribute
    from sentra.agent.pipeline import bot as _bot
    sys.modules["__main__"].bot = _bot  # type: ignore[attr-defined]

    # 3 — replace sys.argv so pipecat's argparse gets the right flags
    sys.argv = ["sentra", "-t", "webrtc", "--host", _HOST, "--port", str(_PORT)]

    # 4 — open browser after the server has had 2 seconds to bind
    url = f"http://{_HOST}:{_PORT}/client"

    def _open() -> None:
        time.sleep(2)
        webbrowser.open(url)

    threading.Thread(target=_open, daemon=True).start()

    console.print(
        f"\n  [bold green]Sentra is starting...[/bold green]\n"
        f"  Server: [cyan]{url}[/cyan]\n"
        f"  [dim]Open the URL in your browser and start talking.[/dim]\n"
        f"  [dim]Press Ctrl+C to stop.[/dim]\n"
    )

    # 5 — blocking; pipecat owns the event loop from here
    from pipecat.runner.run import main as _runner_main
    _runner_main()
