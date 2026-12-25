# Manual verification checklist

Run on an actual Ubuntu desktop with Ollama installed and `llama3.2:3b` available. Record the Ubuntu version, desktop environment and session type (`echo "$XDG_SESSION_TYPE"`) when reporting a result.

| Scenario | Expected result |
| --- | --- |
| Install .deb and start via app menu | Pet is visible with transparent background. |
| Click pet, then drag it | Chat opens on click; dragging changes pet position. |
| Ask "Explain a Linux process simply." | Answer streams into chat; desktop remains responsive. |
| Ask a follow-up about the previous explanation | Previous successful messages are included in the request. |
| Close and reopen chat | Previous messages remain in the same session. |
| Select new conversation | Old messages are cleared from app context. |
| Stop Ollama, then attempt chat | A useful connection error is displayed and the input is restored. |
| Change pet size and walking speed | Pet reflects selected size and speed. |
| Enable login autostart and log out/in | Pet launches automatically; disable again if unwanted. |
| Quit Hapana | Application exits; chat history is not reopened on restart. |
| Test X11 and Wayland with XWayland where available | Note any movement, stacking or input-shape issues. |

The automated tests are headless and mock the backend. This checklist does not imply that every live GUI scenario has already been tested.
