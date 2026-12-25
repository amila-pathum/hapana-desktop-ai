"""Local Ollama adapter. Uses Python's standard library, with no cloud fallback."""
import http.client
import json
import socket

MODEL = "llama3.2:3b"
SYSTEM_PROMPT = ("You are Hapana, my friendly personal mentor and desktop companion. "
                 "Explain everything I ask simply. Be helpful, accurate, and concise. "
                 "Admit uncertainty when needed. You cannot see my screen or operate my computer.")
HOST = "127.0.0.1"
PORT = 11434

class OllamaError(Exception):
    pass

def connection_error(exc):
    if isinstance(exc, (socket.timeout, TimeoutError)):
        return "Ollama took too long to respond. Try again when the model is ready."
    return "Cannot connect to Ollama at localhost:11434. Start it with 'ollama serve' if it is not already running."

def error_response(response):
    try:
        detail = json.loads(response.read(16384)).get("error", "")
    except (ValueError, OSError, AttributeError):
        detail = ""
    if response.status == 404:
        return f"Model unavailable. Check 'ollama list' for {MODEL}. If missing, run 'ollama pull {MODEL}'."
    return f"Ollama returned HTTP {response.status}." + (f" {str(detail)[:500]}" if detail else "")

def stream_chat(messages, host=HOST, port=PORT):
    """Yield response fragments; require a complete Ollama stream."""
    data = {"model": MODEL, "messages": messages, "stream": True,
            "options": {"temperature": 0, "num_predict": 500}}
    conn = http.client.HTTPConnection(host, port, timeout=300)
    try:
        conn.request("POST", "/api/chat", json.dumps(data).encode("utf-8"),
                     {"Content-Type": "application/json"})
        with conn.getresponse() as response:
            if response.status != 200:
                raise OllamaError(error_response(response))
            for raw in response:
                if not raw.strip():
                    continue
                try:
                    obj = json.loads(raw)
                    if not isinstance(obj, dict):
                        raise ValueError("Expected object")
                except (UnicodeError, ValueError) as exc:
                    raise OllamaError("Ollama returned an invalid streaming response.") from exc
                if obj.get("error"):
                    raise OllamaError("Ollama: " + str(obj["error"])[:500])
                message = obj.get("message")
                content = message.get("content", "") if isinstance(message, dict) else ""
                if isinstance(content, str) and content:
                    yield content
                if obj.get("done") is True:
                    return
            raise OllamaError("Ollama closed the connection before completing its answer.")
    except (OSError, http.client.HTTPException) as exc:
        raise OllamaError(connection_error(exc)) from exc
    finally:
        conn.close()

def check_model(host=HOST, port=PORT):
    conn = http.client.HTTPConnection(host, port, timeout=5)
    try:
        conn.request("GET", "/api/tags")
        with conn.getresponse() as response:
            if response.status != 200:
                raise OllamaError(error_response(response))
            try:
                data = json.loads(response.read())
                names = sorted({m.get("name") or m.get("model") for m in data["models"]
                                if isinstance(m, dict) and (m.get("name") or m.get("model"))})
            except (ValueError, KeyError, TypeError, AttributeError) as exc:
                raise OllamaError("Ollama returned an invalid model list.") from exc
            return names
    except (OSError, http.client.HTTPException) as exc:
        raise OllamaError(connection_error(exc)) from exc
    finally:
        conn.close()
