# Sentra Voice Assistant (Pipecat + SmallWebRTC)

Windows-first desktop voice assistant with online LLM (OpenAI) and offline STT/TTS.

## What Works Now
1. **Pipecat pipeline** with SmallWebRTC transport
2. **OpenAI `gpt-4o-mini`** with function calling for tools
3. **STT** via Whisper (local) or Deepgram (cloud)
4. **Offline TTS** via Piper server
5. **Coach mode** and social reels nudging
6. **Tool confirmations** for dangerous actions
7. **Audit log** in `logs/audit.jsonl`

## Architecture Overview

Pipeline stages:
1. Transport: SmallWebRTC (audio in/out)
2. STT: Whisper (local)
3. LLM: OpenAI function calling
4. Tools: Windows automation + safety layer
5. TTS: Piper (local server)
6. Audit: JSONL log

## Setup (Windows)

1. Create and activate a venv:
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```
2. Install dependencies:
```powershell
pip install -r requirements.txt
```
If you already installed `piper-tts` and see `espeakbridge` errors, reinstall the pinned version:
```powershell
pip install --force-reinstall piper-tts==1.3.0
```
3. Set your OpenAI key:
Option A (recommended): set env var
```powershell
setx OPENAI_API_KEY "your-key-here"
```
Option B: set `openai.api_key` in `config.yaml`
4. Download a Piper voice (example):
```powershell
python -m piper.download_voices en_US-amy-medium --download-dir "C:\models\piper"
```
5. Start Piper HTTP server:
```powershell
python -m piper.http_server --model "C:\models\piper\en_US-amy-medium.onnx" --port 5002
```
6. Run the bot:
```powershell
python bot.py -t webrtc
```

Note: Update app paths in `config.yaml` to match your machine.

## Type Checking

After cloning the repository, you can verify static type safety quickly with:

```bash
pyright
```

The `pyrightconfig.json` file defines the project roots and strictness level. This command will exit with a non‑zero status if any type errors are found.
## Troubleshooting

**Piper error: `ImportError: cannot import name 'espeakbridge'`**
Reinstall the pinned Piper version:
```powershell
pip install --force-reinstall piper-tts==1.3.0
```

**Piper server exits immediately**
Make sure you’re running the HTTP server module:
```powershell
python -m piper.http_server --model "C:\models\piper\en_US-amy-medium.onnx" --port 5002
```

**WebRTC server exits immediately**
Run with verbose logging:
```powershell
python bot.py -t webrtc -v
```
Paste the output and I’ll patch the exact issue.

## Tools
1. `open_app(app_name)`
2. `focus_window(window_name)`
3. `close_app(process_name)` → confirmation required
4. `confirm_action(action_id)`
5. `type_text(text)`
6. `open_url(url)`
7. `search_web(query)`
8. `open_path(path)`
9. `move_mouse(x, y, duration?)`
10. `click_mouse(button?, clicks?)`
11. `scroll_mouse(amount)`
12. `key_combo(keys)`
13. `select_all()`
14. `delete_selection()`
15. `replace_text(text)`
16. `start_timer(minutes)`
17. `list_running_apps()`
18. `detect_active_app()`
19. `detect_camera_presence_mood()`
20. `set_mode(mode)`

## Safety + Privacy
1. Screen/camera features are opt-in in `config.yaml`.
2. Dangerous actions require confirmation (`permissions.require_confirmation_tools`).
3. Audit log: `logs/audit.jsonl`.
4. Camera analysis is coarse presence + mood hint only.

## Latency Tuning Tips
1. **STT**: Use smaller Whisper models (`tiny`, `base`, `small`) for speed.
2. **TTS**: Use smaller Piper voices and local SSD.
3. **VAD**: Silero VAD keeps latency low for turn detection.
4. **LLM**: Keep `max_tokens` small for tool-heavy turns.

## Config Tips
1. Add friendly app aliases under `apps.aliases` (e.g., `chrome.exe`, `vs code`).
2. `webrtc.idle_timeout_secs` reduces audio/video idle disconnects.
3. `stt.no_speech_prob` can be lowered (e.g., `0.2`) for more aggressive detection.
4. To use Deepgram STT, set `stt.provider: deepgram` and fill `deepgram.api_key`.
