# Sentra

> **Sentra** is an open-source, Windows-first AI desktop assistant.  
> It listens, understands, and acts — opening apps, controlling your mouse and keyboard, capturing your screen, and keeping you focused — all through natural voice.

[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue?logo=python&logoColor=white)](https://www.python.org/)
[![uv](https://img.shields.io/badge/package%20manager-uv-blueviolet)](https://github.com/astral-sh/uv)
[![Pipecat](https://img.shields.io/badge/powered%20by-Pipecat-orange)](https://github.com/pipecat-ai/pipecat)
[![Windows](https://img.shields.io/badge/platform-Windows-informational?logo=windows)](https://www.microsoft.com/windows)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

---

## Table of Contents

- [Features](#features)
- [Architecture](#architecture)
- [Quick Start](#quick-start)
- [Configuration](#configuration)
- [Providers](#providers)
- [Tools Reference](#tools-reference)
- [Design Patterns](#design-patterns)
- [Contributing](#contributing)
- [License](#license)

---

## Features

| Category | What Sentra does |
|---|---|
| **Voice I/O** | Real-time WebRTC audio via Pipecat + SmallWebRTC |
| **STT** | Whisper (local, offline) or Deepgram (cloud, low-latency) |
| **LLM** | OpenAI function calling (gpt-4o-mini by default); optional local llama-cpp |
| **TTS** | Piper HTTP server (local, offline) |
| **Desktop control** | Open/close apps, type text, mouse & keyboard, screen capture |
| **Screen awareness** | Identify active app and window title |
| **Camera awareness** | Detect presence and coarse mood (smile detection via OpenCV) |
| **Focus coaching** | Coach / Strict modes; social-reels nudging with sliding-window tracking |
| **Safety layer** | Confirmation flow for destructive actions; full JSONL audit log |
| **Privacy first** | Screen and camera features are **opt-in** in config |

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                         Sentra Runtime                          │
│                                                                 │
│  Browser / WebRTC client                                        │
│         │                                                       │
│         ▼                                                       │
│  ┌─────────────────┐   SmallWebRTC transport                    │
│  │  Transport layer │◄──────────────────────────────────────┐  │
│  │  (WebRTC audio) │                                         │  │
│  └────────┬────────┘                                         │  │
│           │ audio frames                                     │  │
│           ▼                                                  │  │
│  ┌─────────────────┐                                         │  │
│  │   STT Provider  │  Whisper (local) │ Deepgram (cloud)    │  │
│  └────────┬────────┘                                         │  │
│           │ transcript                                       │  │
│           ▼                                                  │  │
│  ┌─────────────────┐                                         │  │
│  │  LLM + Tools    │  OpenAI function calling                │  │
│  │   (OpenAI)      │──► ToolContext ──► PermissionManager   │  │
│  └────────┬────────┘         │              │               │  │
│           │ speech text      │ tool result  │               │  │
│           ▼                  ▼              ▼               │  │
│  ┌─────────────────┐   ┌──────────┐  ┌──────────────┐      │  │
│  │   TTS Provider  │   │  Desktop │  │  AuditLogger │      │  │
│  │  (Piper HTTP)   │   │  Tools   │  │  (JSONL)     │      │  │
│  └────────┬────────┘   └──────────┘  └──────────────┘      │  │
│           │ audio frames                                     │  │
│           └──────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────┘

sentra/
├── core/                  Config · State · Audit · Permissions · Social
├── providers/             Pluggable STT / TTS / LLM (Strategy pattern)
│   ├── base.py            STTProvider · TTSProvider · LLMProvider (ABCs)
│   ├── factory.py         build_stt/tts/llm_provider()
│   ├── stt/whisper.py     WhisperSTTProvider
│   ├── tts/piper.py       PiperTTSProvider
│   └── llm/local.py       RuleBasedLLMProvider · LlamaCppLLMProvider
├── desktop/               Windows automation (mouse · keyboard · screen · camera)
├── transport/pipecat/     Pipecat WebRTC adapter + async tool wrappers
├── voice/                 Local audio recording (used by legacy mode)
└── legacy/                Push-to-talk fallback (keyboard hold)
```

---

## Quick Start

### Prerequisites

- Windows 10/11
- Python 3.11+
- [uv](https://github.com/astral-sh/uv) — `pip install uv`
- OpenAI API key (or Deepgram key for cloud STT)
- [Piper TTS](https://github.com/rhasspy/piper) voice model

### 1. Clone and install

```powershell
git clone https://github.com/your-username/sentra.git
cd sentra
uv sync
```

### 2. Configure

```powershell
Copy-Item config.example.yaml config.yaml
```

Edit `config.yaml` — at minimum set your OpenAI key:

```yaml
openai:
  api_key: "sk-..."   # or set OPENAI_API_KEY env var
```

### 3. Download a Piper voice

```powershell
uv run python -m piper.download_voices en_US-amy-medium --download-dir "C:\models\piper"
```

Update `config.yaml`:

```yaml
piper:
  server_url: http://localhost:5002
  voice: en_US-amy-medium
```

### 4. Start the Piper TTS server

```powershell
uv run python -m piper.http_server --model "C:\models\piper\en_US-amy-medium.onnx" --port 5002
```

### 5. Run Sentra

```powershell
uv run python bot.py -t webrtc
```

Open the WebRTC client URL printed in the terminal and start talking.

---

## Configuration

All configuration lives in `config.yaml` (copy from `config.example.yaml`). It is **never committed** (in `.gitignore`).

| Section | Key options |
|---|---|
| `stt.provider` | `whisper` (local) · `deepgram` (cloud) |
| `openai.model` | `gpt-4o-mini` · `gpt-4o` · any OpenAI model |
| `piper.server_url` | URL of your running Piper HTTP server |
| `modes.mode` | `normal` · `coach` · `strict` |
| `privacy.screen_awareness_enabled` | `true` / `false` |
| `privacy.camera_awareness_enabled` | `true` / `false` |
| `social.enabled` | Enable reels-usage nudging |
| `permissions.require_confirmation_tools` | List of tools that require a spoken confirmation |
| `apps.open_app` | Per-app launch commands (`chrome`, `vscode`, …) |
| `webrtc.idle_timeout_secs` | Disconnect idle WebRTC sessions |

> **Tip:** Set `stt.no_speech_prob: 0.2` to reduce false-positive transcriptions in noisy environments.

---

## Providers

Sentra uses the **Strategy pattern** for all AI providers. Swapping or adding one never touches the pipeline code — only `providers/factory.py`.

### Available providers

| Layer | Provider | Key |
|---|---|---|
| STT | Whisper (faster-whisper, local) | `whisper` |
| STT | Deepgram (cloud, real-time) | `deepgram` |
| TTS | Piper HTTP (local server) | *(default)* |
| LLM | OpenAI (pipecat pipeline) | *(default)* |
| LLM | llama-cpp-python (offline) | `llama_cpp` |

### Adding a new STT provider

1. Subclass `STTProvider` in `sentra/providers/stt/`:

```python
# sentra/providers/stt/azure.py
from sentra.providers.base import STTProvider, STTResult

class AzureSTTProvider(STTProvider):
    def __init__(self, config: STTConfig) -> None:
        ...

    def transcribe(self, audio_path: str) -> STTResult:
        ...
        return STTResult(text=transcript, language="en")
```

2. Register it in `sentra/providers/factory.py`:

```python
def build_stt_provider(config: STTConfig) -> STTProvider:
    if config.provider == "azure":
        from sentra.providers.stt.azure import AzureSTTProvider
        return AzureSTTProvider(config)
    ...
```

3. Add any config keys to `STTConfig` in `sentra/core/config.py`.

The same pattern applies to TTS (`TTSProvider`) and standalone LLM (`LLMProvider`).

### Installing optional dependencies

`llama-cpp-python` requires a C/C++ compiler (MSVC on Windows). Install it separately once you have [Visual Studio Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/) installed:

```powershell
uv pip install "sentra[llm]"
```

---

## Tools Reference

Sentra exposes 23 tools to the LLM via OpenAI function calling.

| Tool | Description |
|---|---|
| `open_app(app_name)` | Launch a configured app by alias |
| `focus_window(window_name)` | Bring a window to the foreground |
| `close_app(process_name)` | Terminate a process *(requires confirmation)* |
| `confirm_action(action_id)` | Approve a pending confirmation |
| `type_text(text)` | Type text into the active window |
| `open_url(url)` | Open URL in the default browser |
| `open_path(path)` | Open a file or folder with its default app |
| `search_web(query)` | Open a Google search in the browser |
| `list_monitors()` | List connected monitors and geometry |
| `capture_screen(monitor?, region?)` | Take a screenshot and send it to the LLM |
| `move_mouse(x, y)` | Move the cursor |
| `click_mouse(button?, clicks?)` | Click at current or given position |
| `scroll_mouse(amount)` | Scroll the wheel |
| `key_combo(keys)` | Send a keyboard shortcut (e.g. `["ctrl","s"]`) |
| `press_key(key, presses?)` | Press a single key |
| `select_all()` | Ctrl+A in the active window |
| `delete_selection()` | Delete selected text |
| `replace_text(text)` | Select all and type replacement |
| `start_timer(minutes)` | Non-blocking background timer |
| `list_running_apps()` | List running processes |
| `detect_active_app()` | Get foreground window + process name |
| `detect_camera_presence_mood()` | Detect face presence and mood hint |
| `set_mode(mode)` | Switch to `normal` / `coach` / `strict` |

### Adding a new tool

1. Implement the function in `sentra/desktop/tools.py` — return a `ToolResult`.
2. Register it in `build_tool_registry()`.
3. Add the async wrapper in `sentra/transport/pipecat/tools.py`.
4. Add the `FunctionSchema` in `sentra/transport/pipecat/app.py → _build_function_schemas()`.
5. Add the tool name to `_register_tools()` and to `SYSTEM_PROMPT`.

---

## Design Patterns

| Pattern | Where | Why |
|---|---|---|
| **Strategy** | `sentra/providers/base.py` | Swap STT/TTS/LLM without touching the pipeline |
| **Factory Method** | `sentra/providers/factory.py` | Decouple provider construction from usage |
| **Registry** | `sentra/desktop/tools.py · ToolRegistry` | Discover and invoke tools by name at runtime |
| **Context Object** | `sentra/transport/pipecat/tools.py · ToolContext` | Pass cross-cutting concerns (audit, permissions, state) without parameter drilling |
| **Decorator** | `sentra/transport/pipecat/tools.py · @audited_tool` | Wrap every tool handler with logging and result-callback in one place |
| **Template Method** | `sentra/providers/base.py` | ABCs define the interface; subclasses fill in provider-specific logic |

---

## Troubleshooting

**`ImportError: cannot import name 'espeakbridge'`**

```powershell
uv pip install --force-reinstall piper-tts==1.3.0
```

**Piper server exits immediately**

```powershell
uv run python -m piper.http_server --model "C:\models\piper\en_US-amy-medium.onnx" --port 5002
```

**WebRTC disconnects immediately**

```powershell
uv run python bot.py -t webrtc -v
```

Check `logs/audit.jsonl` for the last events before disconnection.

**`llama-cpp-python` build fails**

Install [Visual Studio Build Tools](https://visualstudio.microsoft.com/visual-cpp-build-tools/) with the **Desktop development with C++** workload, then:

```powershell
uv pip install "sentra[llm]"
```

---

## Contributing

Contributions are welcome. Please follow these steps:

1. Fork the repository and create a feature branch:
   ```bash
   git checkout -b feat/my-feature
   ```
2. Install dev dependencies:
   ```powershell
   uv sync
   ```
3. Run the type checker before opening a PR:
   ```powershell
   uv run pyright
   ```
4. Keep commits small and focused. Follow [Conventional Commits](https://www.conventionalcommits.org/).
5. Open a pull request against `develop`.

### Project structure for contributors

```
sentra/
├── core/           # Touch here to change config schema, state, or audit
├── providers/      # Add new STT/TTS/LLM providers here
├── desktop/        # Add new automation tools here
├── transport/      # Change the Pipecat pipeline or WebRTC wiring here
└── legacy/         # Push-to-talk mode — minimal changes expected
```

---

## License

MIT © 2026 Sifat Hasan. See [LICENSE](LICENSE) for details.
