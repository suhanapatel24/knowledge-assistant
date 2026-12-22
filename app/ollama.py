"""Minimal client for the local Ollama server."""
import json
import os
import urllib.request

EMBED_MODEL = os.environ.get("EMBED_MODEL", "nomic-embed-text")
CHAT_MODEL = os.environ.get("CHAT_MODEL", "llama3.2:3b")


def _post(path: str, body: dict) -> dict:
    host = os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434")
    request = urllib.request.Request(
        host + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        return json.load(response)


def embed(texts: list[str], kind: str) -> list[list[float]]:
    # nomic-embed-text expects a task prefix: search_document or search_query.
    inputs = [f"{kind}: {text}" for text in texts]
    return _post("/api/embed", {"model": EMBED_MODEL, "input": inputs})["embeddings"]


def chat(system: str, user: str, schema: dict) -> str:
    reply = _post("/api/chat", {
        "model": CHAT_MODEL, "stream": False, "format": schema,
        "options": {"temperature": 0, "seed": 1},
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
    })
    return reply["message"]["content"]
