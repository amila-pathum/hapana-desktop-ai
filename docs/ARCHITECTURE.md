# Architecture and engineering decisions

## Components

- **hapana.py** handles the transparent GTK window, Cairo animation, desktop position, pointer events, pet states, and settings menu.
- **chat_window.py** handles conversation rendering, text input, session history, and background Ollama work.
- **ollama_client.py** uses Python's standard-library HTTP client to interact with Ollama at the fixed loopback address 127.0.0.1:11434. It handles model discovery, streamed NDJSON responses, explicit backend errors, and incomplete responses.
- **scripts/build-deb.sh** stages a clean Debian filesystem tree and builds an architecture-independent installer.

## Data flow

1. User sends a prompt in the GTK chat window.
2. The app constructs a message list including system instructions, completed conversation turns and the new prompt.
3. A daemon worker makes a POST to `/api/chat` with model `llama3.2:3b`, streaming enabled, temperature 0 and a 500-token output limit.
4. The adapter yields individual content fragments and requires a final completion marker.
5. The worker puts chunk, completion or error events on a thread-safe queue.
6. A GLib timer drains the queue on the GTK main thread and displays each fragment. Only successful turns become conversation history.
7. The pet shows a thinking message until the request finishes. Errors restore the prompt if the input has not been overwritten.

## Why these decisions?

| Decision | Trade-off |
| --- | --- |
| GTK 3/PyGObject | Lightweight native Linux integration, but needs system packages. |
| Cairo procedural animation | Small reusable assets with no large sprite downloads, but animation quality depends on code. |
| Separate Ollama adapter | Enables HTTP protocol testing independently of the GUI. |
| Background worker and queue | Prevents network waits freezing the UI; only one active request is allowed. |
| Local-only fixed endpoint | Reduces external data exposure, but model and port selection are not configurable yet. |
| In-memory history | Simple privacy-oriented default; history is not persisted across restarts. |
| XWayland positioning | Enables window movement on many desktop sessions but carries compositor compatibility limitations. |
| Debian package | Straightforward Ubuntu installation; RPM and Flatpak are not supported. |

## Security and boundaries

Hapana never treats model responses as executable commands. No shell calls, remote endpoints, or third-party AI credentials are available to the model. A response is displayed as text. The explicit loopback HTTP client does not use HTTP proxy environment settings.

## Known limitations

- Long chat histories are not summarized or bounded by an explicit context management strategy.
- The streaming HTTP read has a 300-second timeout; there is no cancel-generation control yet.
- GTK integration and transparency need native desktop testing.
- Native Wayland support, localization, and persistent user settings are future work.
- Voice, long-term memory and system automation are roadmap ideas, not implemented features.
