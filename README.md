# Hapana — Local AI Desktop Companion

A lightweight animated companion for Ubuntu Linux, combining a miniature robot-cat desktop pet with an offline-capable chat interface powered by Ollama.

<p align="center">
  <img src="docs/hapana-animation.gif" width="500" alt="Hapana robot cat walking and jumping using the application renderer">
</p>
<p align="center"><em>Enlarged animation preview generated from the application’s Cairo renderer.</em></p>

Hapana began as a playful desktop pet and evolved into an interactive learning companion. The project connects a GTK desktop application to a locally hosted language model without requiring a cloud API, API keys, or changes to an existing Ollama chatbot.

## Features

- Transparent animated desktop pet with walking, sleep, and happy poses.
- Click to chat, drag to reposition, and right-click for movement and size controls.
- Real-time streaming replies from **Llama 3.2 (3B)** through the local Ollama API.
- In-memory conversation history; start a new conversation at any time.
- Background inference requests keep the GTK interface responsive.
- CPU and battery status, adjustable walking speed, and optional login autostart.
- Headless animation checks, mock HTTP integration tests, and a Debian package builder.

## Technology stack

| Layer | Technology |
| --- | --- |
| Desktop application | Python 3, GTK 3, PyGObject |
| Animation | Cairo 2D drawing |
| Local AI | Ollama, Llama 3.2 (3B) |
| Communication | HTTP, JSON, NDJSON streaming |
| Concurrency | Python worker threads, thread-safe queue, GLib event loop |
| Testing | Python unittest, mock HTTP server, headless rendering |
| Distribution | Debian (.deb), GitHub Actions workflow |

## Architecture

```mermaid
flowchart LR
    A[Desktop pet / GTK UI] --> B[Chat window]
    B --> C[Worker thread]
    C --> D[Ollama adapter]
    D --> E[Local Ollama API]
    E --> F[Llama 3.2 3B]
    F --> E --> D
    D --> G[Thread-safe event queue]
    G --> B
```

The GTK main thread handles drawing and interactions. A background thread calls the Ollama API and places response fragments in a queue. The GLib event loop drains that queue and updates the conversation safely. No GTK widget is modified by the worker thread.

See [architecture and design notes](docs/ARCHITECTURE.md) for implementation details and limitations.

## Quick start on Ubuntu

### 1. Install the desktop dependencies

```bash
sudo apt update
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0
```

Install [Ollama](https://ollama.com/) separately if it is not already installed. Check your existing local models:

```bash
ollama list
```

Only if `llama3.2:3b` is absent, download it:

```bash
ollama pull llama3.2:3b
```

If the Ollama service is not running, start it in a separate terminal with `ollama serve`.

### 2. Run from source

From the repository root:

```bash
/usr/bin/python3 src/hapana/hapana.py --check-model
/usr/bin/python3 src/hapana/hapana.py
```

Use Ubuntu's system Python because the GTK and Cairo bindings are installed by apt.

### 3. Build an installer

```bash
bash scripts/build-deb.sh
sudo apt install ./dist/Hapana_Desktop_Pet_2.0.0_all.deb
hapana
```

If upgrading, quit any earlier Hapana instance first.

## Controls

| Action | Result |
| --- | --- |
| Click Hapana | Jump and open the chat window |
| Drag Hapana | Reposition the pet |
| Right-click | Chat, roaming, follow mouse, stay, size, speed, system status, login options |
| Enter in chat | Send a message |
| Shift + Enter | Insert a new line |
| New conversation icon | Clear the current conversation |
| Close chat | Hide it while retaining session history |

## Tests

No model download or live Ollama instance is needed for the automated tests.

```bash
/usr/bin/python3 -m unittest discover -s tests -v
/usr/bin/python3 src/hapana/hapana.py --self-test
```

The HTTP tests cover model discovery, streamed replies with Unicode, request history and inference options, missing models, invalid or interrupted streams, and connection failures. The headless self-test renders 40 animation poses and checks five size layouts.

The included GitHub Actions workflow is configured to run these tests and build an installable package on pushes and pull requests. It will run when the repository is published with Actions enabled.

## Repository layout

```text
hapana-desktop-ai/
├── src/hapana/
│   ├── hapana.py           # Animation, desktop movement and launcher
│   ├── chat_window.py      # GTK conversation interface and worker queue
│   └── ollama_client.py    # Local HTTP / streaming adapter
├── tests/
│   └── test_ollama.py
├── packaging/debian/      # Debian control file, launcher and icon
├── scripts/build-deb.sh   # Reproducible installer build procedure
├── docs/                  # Preview, development notes and manual test plan
├── .github/workflows/     # Continuous integration
├── CHANGELOG.md
└── README.md
```

## Privacy and limitations

- Chat requests are sent to the loopback address `127.0.0.1:11434`. Hapana has no cloud fallback.
- Conversation history is retained in memory only; quitting or clearing the conversation removes it from Hapana. Ollama's own settings remain independent.
- The application has no AI-driven command execution, microphone access, or screen-reading capability.
- Desktop positioning requires X11 or XWayland. Some Wayland compositors may restrict movement or always-on-top behavior.
- Roaming is limited to the primary monitor. Responses depend on the quality and performance of the installed model.
- Headless tests and simulated Ollama tests are not a substitute for live GUI and inference testing. See the [manual test plan](docs/MANUAL_TESTS.md).

## Roadmap

- [ ] Opt-in persistent conversation history
- [ ] Configurable local model selection
- [ ] More expressive animations and desktop interaction
- [ ] Voice input and output
- [ ] Native Wayland support

## Development

This is an AI-assisted personal software engineering portfolio project. The current milestone is v2.0: desktop pet plus local AI chat. The application is intentionally split into UI, HTTP client, and packaging components to make future changes easier to test.

See [CHANGELOG](CHANGELOG.md) for the project's evolution.
