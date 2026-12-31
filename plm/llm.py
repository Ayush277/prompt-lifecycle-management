"""Model runtime: talks to a local Ollama server and caches every answer so that experiments can be repeated."""
from __future__ import annotations

import hashlib
import json
import sqlite3
import threading
import time
import urllib.error
import urllib.request

URL = "http://127.0.0.1:11434"
OPTIONS = {"temperature": 0, "seed": 7, "num_predict": 24, "num_ctx": 1024}


class LLMUnavailable(RuntimeError):
    """The local model server is not running or does not have the model."""


class Ollama:
    def __init__(self, cache: str = ":memory:", url: str = URL):
        self.url, self.calls = url, 0
        self._db = sqlite3.connect(cache, check_same_thread=False)
        self._db.execute("CREATE TABLE IF NOT EXISTS cache(key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        self._lock = threading.Lock()

    def chat(self, model: str, system: str, user: str, fresh: bool = False) -> dict:
        """Return the text, the seconds, the token counts and whether the answer was stored, for one system prompt and one user message."""
        body = {"model": model, "stream": False, "keep_alive": "10m", "options": OPTIONS,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
        return self._cached("/api/chat", body, lambda r: {"text": r["message"]["content"], "tokens_in": r.get("prompt_eval_count", 0),
                                                          "tokens_out": r.get("eval_count", 0), "writing": r.get("eval_duration", 0) / 1e9}, fresh)

    def embed(self, texts: list[str], model: str = "all-minilm") -> list[list[float]]:
        """Return one unit-length sentence embedding for each text."""
        return [self._cached("/api/embed", {"model": model, "input": t}, lambda r: {"text": r["embeddings"][0]})["text"] for t in texts]

    def ready(self, model: str) -> bool:
        """True when the server is running and has the model."""
        try:
            with urllib.request.urlopen(self.url + "/api/tags", timeout=3) as response:
                return any(m["name"] in (model, model + ":latest") for m in json.load(response)["models"])
        except OSError:
            return False

    def _cached(self, path: str, body: dict, pick, fresh: bool = False) -> dict:
        key = hashlib.sha256((path + json.dumps(body, sort_keys=True)).encode()).hexdigest()
        with self._lock:
            row = self._db.execute("SELECT value FROM cache WHERE key=?", (key,)).fetchone()
        if row and not fresh:
            return {**json.loads(row[0]), "cached": True}
        start = time.perf_counter()
        value = {**pick(self._post(path, body)), "seconds": round(time.perf_counter() - start, 4)}
        with self._lock, self._db:
            self.calls += 1
            self._db.execute("INSERT OR REPLACE INTO cache VALUES(?,?)", (key, json.dumps(value)))
        return {**value, "cached": False}

    def _post(self, path: str, body: dict) -> dict:
        request = urllib.request.Request(self.url + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=180) as response:
                return json.load(response)
        except urllib.error.HTTPError as e:
            raise LLMUnavailable(f"{body['model']}: {e.read().decode(errors='ignore')[:200]}") from e
        except (urllib.error.URLError, TimeoutError) as e:
            raise LLMUnavailable("Start the model server first: ollama serve") from e
