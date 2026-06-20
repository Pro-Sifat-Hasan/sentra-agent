# Sentra

> **Sentra** is an open-source, Windows-first AI desktop assistant.
> It listens, understands, and acts — opening apps, controlling your mouse and keyboard, reading your screen, and keeping you focused — all through natural voice.

[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue?logo=python&logoColor=white)](https://www.python.org/)
[![Windows](https://img.shields.io/badge/platform-Windows-informational?logo=windows)](https://www.microsoft.com/windows)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

---

## Table of Contents

- [What is Sentra?](#what-is-sentra)
- [Features](#features)
- [Quick Start](#quick-start)
- [Configuration](#configuration)
- [What you can ask Sentra](#what-you-can-ask-sentra)
- [Privacy & Safety](#privacy--safety)
- [Troubleshooting](#troubleshooting)
- [Contributing](#contributing)
- [License](#license)

---

## What is Sentra?

Sentra is a voice-controlled assistant that lives on your Windows PC. You talk to
it the way you'd talk to a person — *"open Chrome,"* *"what's on my screen?,"*
*"set a 20-minute focus timer"* — and it actually does it.

It can run **fully offline** for privacy, or use cloud services for the lowest
latency. You choose, and you set everything up from a single friendly menu — there
are **no config files to edit and nothing to clone**.

---

## Features

| | What Sentra does |
|---|---|
| 🎙️ **Natural voice** | Talk to Sentra in real time and hear it talk back |
| 🖥️ **Controls your desktop** | Opens and closes apps, types, clicks, scrolls, and uses keyboard shortcuts for you |
| 👀 **Sees your screen** | Looks at what's on screen to answer questions and help you act |
| 📋 **Handles files & clipboard** | Reads and writes files, copies and pastes, opens folders and links |
| 🎵 **Media & system control** | Play/pause music, skip tracks, adjust the volume |
| 🎯 **Keeps you focused** | Coach and Strict modes gently nudge you away from time-sink sites |
| 🔒 **Private by design** | Runs offline if you want; screen and camera features are off until you turn them on |
| 🛡️ **Asks before risky actions** | Confirms before closing apps, running commands, or overwriting files |
| 🌐 **Offline or cloud** | Pick local-and-private or cloud-and-fast for speech and AI — your call |

---

## Quick Start

Sentra is a single command. **Install it, run `sentra`, and the interactive menu
does the rest** — keys, setup, downloads, a health check, and launching the
assistant.

### Prerequisites

- Windows 10 or 11
- Python 3.11 or newer
- An OpenAI API key for the smartest replies (optional — you can run fully local). You enter this *inside* the app.

### 1. Install

```powershell
pip install sentra
```

### 2. Run

```powershell
sentra
```

That opens the Sentra menu. Move with the **arrow keys** and press **Enter** —
no numbers to type:

```
╭──────────────────────────────────────────────────────╮
│   ███████╗███████╗███╗   ██╗████████╗██████╗  █████╗  │
│   ██╔════╝██╔════╝████╗  ██║╚══██╔══╝██╔══██╗██╔══██╗ │
│   ███████╗█████╗  ██╔██╗ ██║   ██║   ██████╔╝███████║ │
│   ╚════██║██╔══╝  ██║╚██╗██║   ██║   ██╔══██╗██╔══██║ │
│   ███████║███████╗██║ ╚████║   ██║   ██║  ██║██║  ██║ │
│   ╚══════╝╚══════╝╚═╝  ╚═══╝   ╚═╝   ╚═╝  ╚═╝╚═╝  ╚═╝ │
│   Desktop Voice Assistant                             │
╰────────────────────────── v0.1.0 ───────────────────╯
╭───────────────────── Current setup ──────────────────╮
│        AI  openai · gpt-4o-mini      ● ready          │
│ Listening  parakeet                  ● ready          │
│     Voice  en_US-amy-medium          ● ready          │
╰──────────────────────────────────────────────────────╯

╭──────────────────────────────╮
│  What would you like to do?  │
╰──────────────────────────────╯
❯  (↑/↓ then Enter)
 ❯ Start session          Talk to Sentra now
   Setup wizard           Set everything up, guided
   Configure AI           How Sentra thinks
   Configure listening    How Sentra hears you
   Configure voice        How Sentra sounds
   Download models        Get the offline models
   Doctor                 Check it's all ready
   Reset settings         Back to defaults
   Exit                   Quit Sentra
```

The highlighted row shows as a coloured bar, and each option has a short note
on the right.

On first launch the **Setup wizard** runs automatically. Walk through it once,
then choose **Start session** — Sentra gets everything ready, opens your browser,
and you start talking. The header always shows a live status panel so you can see
what's ready at a glance.

> **Running from the source code instead?** `uv sync` then `uv run sentra`.

---

## Configuration

There are **no configuration files to manage.** Everything is set through the
`sentra` menu and saved automatically — you never open or edit anything by hand.
Choose **Reset settings** any time to start over.

| Menu action | What it does |
|---|---|
| **Configure AI** | Choose how Sentra thinks — a fast cloud model or a private offline one — and enter your API key |
| **Configure Listening** | Choose how Sentra hears you: fully offline, or a low-latency cloud option |
| **Configure Voice** | Pick the voice Sentra speaks with (downloaded and started for you) |
| **Setup Wizard** | All of the above, plus keys, in one guided flow |
| **Download models** | Get the offline listening and voice models |
| **Doctor** | Checks your keys, models, voice, and that everything is wired up |

---

## What you can ask Sentra

Just say it out loud — for example:

- *"Open Chrome and search for the weather."*
- *"What app am I in right now?"*
- *"Can you see my screen? What's that error say?"*
- *"Copy this and paste it into Notepad."*
- *"Turn the volume down and pause the music."*
- *"Set a 25-minute focus timer."*
- *"Put me in strict mode — I need to study."*
- *"What time is it?"*

Sentra takes the action and tells you what it did. For anything sensitive — like
closing an app, running a command, or overwriting a file — it explains the action
and waits for your **spoken confirmation** first.

---

## Privacy & Safety

- **Offline option.** Sentra can listen, think, and speak entirely on your PC with
  no data leaving the machine.
- **Opt-in awareness.** Screen reading and camera presence are **off by default**
  and only run when you enable them.
- **Confirm-before-act.** Destructive actions always require your explicit approval.
- **Activity log.** Everything Sentra does is recorded locally at
  `~/.sentra/logs/audit.jsonl` so you can review it.

---

## Troubleshooting

**No voice / Sentra isn't speaking**

Run **Doctor** from the menu. If it says the voice is missing, use
**Download models → voice**. Sentra starts and stops the voice service for you —
you never launch anything by hand.

**Something isn't working after setup**

Run **Doctor** to see exactly what's missing (a key, a model, or the voice), then
fix that one item from the menu.

**Want to start completely fresh**

Choose **Reset settings**, then run the **Setup Wizard** again.

---

## Contributing

Contributions are welcome.

1. Fork the repository and create a feature branch:
   ```bash
   git checkout -b feat/my-feature
   ```
2. Install dependencies:
   ```powershell
   uv sync
   ```
3. Run the type checker before opening a pull request:
   ```powershell
   uv run pyright
   ```
4. Keep commits small and focused, and follow [Conventional Commits](https://www.conventionalcommits.org/).
5. Open a pull request against `develop`.

---

## License

MIT © 2026 Sifat Hasan. See [LICENSE](LICENSE) for details.
