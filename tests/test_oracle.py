"""The optional Ollama interpretations: client, prompt and sources.

A small fake Ollama server stands in for the real one, so these run anywhere.
"""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from tahuti import oracle
from tahuti.cards import BY_ID
from tahuti.spreads import BY_KEY


class FakeOllama(BaseHTTPRequestHandler):
    models = ["nomic-embed-text:latest", "llama3.2:latest", "qwen3:8b"]
    reply = ["The ", "<thi", "nk>hidden</th", "ink>Tower ", "falls [1]."]
    no_think = False        # behave like a model that can't switch thinking
    seen: list = []

    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/api/tags":
            self._send(200, json.dumps({"models": [{"name": m} for m in self.models]}).encode())
        else:
            self._send(404, b"{}")

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeOllama.seen.append(body)
        if self.no_think and "think" in body:
            self._send(400, json.dumps({"error": f'"{body["model"]}" does not support thinking'}).encode())
            return
        if body["model"] == "broken":
            lines = [json.dumps({"error": "model ran out of memory"})]
        else:
            lines = [json.dumps({"message": {"content": t}, "done": False}) for t in self.reply]
            lines.append(json.dumps({"message": {"content": ""}, "done": True}))
        self._send(200, ("\n".join(lines) + "\n").encode(), "application/x-ndjson")


@pytest.fixture
def server():
    FakeOllama.seen = []
    FakeOllama.no_think = False
    srv = ThreadingHTTPServer(("127.0.0.1", 0), FakeOllama)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def test_status_picks_a_preferred_chat_model(server):
    st = oracle.Ollama(server, model="").status()
    assert st["available"] and st["model"] == "qwen3:8b"
    assert "nomic-embed-text:latest" not in st["models"]       # embedding models aren't offered
    assert oracle.Ollama(server, model="llama3.2").status()["model"] == "llama3.2:latest"


def test_status_when_ollama_is_missing():
    st = oracle.Ollama("http://127.0.0.1:9", model="").status()
    assert st == {"available": False, "url": "http://127.0.0.1:9", "model": "", "models": []}


def test_chat_streams_and_hides_thinking(server):
    out = "".join(oracle.Ollama(server).chat_stream([{"role": "user", "content": "hi"}], "qwen3:8b"))
    assert out == "The Tower falls [1]."
    sent = FakeOllama.seen[0]
    assert sent["stream"] is True and sent["think"] is False
    assert sent["options"]["num_ctx"] == oracle.NUM_CTX


def test_chat_retries_without_think_for_models_that_cant(server):
    FakeOllama.no_think = True
    out = "".join(oracle.Ollama(server).chat_stream([], "llama3.2:latest"))
    assert out == "The Tower falls [1]." and "think" not in FakeOllama.seen[-1]


def test_chat_errors_are_reported(server):
    with pytest.raises(oracle.OllamaError, match="out of memory"):
        list(oracle.Ollama(server).chat_stream([], "broken"))
    with pytest.raises(oracle.OllamaError, match="Couldn't reach"):
        list(oracle.Ollama("http://127.0.0.1:9").chat_stream([], "qwen3:8b"))


def test_think_filter_across_pieces():
    f = oracle.ThinkFilter()
    pieces = ["a<", "think>x", "y</thi", "nk>b <", "c"]
    assert "".join(f.feed(p) for p in pieces) + f.buf == "ab <c"


def test_excerpt_centres_on_the_card():
    text = ("Filler words here. " * 60) + "The Tower is the destruction of the old. " + ("More. " * 60)
    ex = oracle.excerpt(text, ["Tower"], 200)
    assert "Tower" in ex and len(ex) <= 210 and ex.startswith("… ") and ex.endswith(" …")
    assert oracle.excerpt("short text", ["x"], 200) == "short text"


def test_reading_prompt_has_cards_dignities_and_numbered_sources():
    s = BY_KEY["three"]
    cards = [BY_ID["atu-16"], BY_ID["cups-3"], BY_ID["swords-3"]]
    items = [{"card": c, "label": s.positions[i][0], "meaning": s.positions[i][1],
              "dignity": ("ill-dignified", "Weakened.") if i == 1 else None}
             for i, c in enumerate(cards)]
    srcs = [oracle.Source(1, "The Book of Thoth", 108, "The Tower ...", "The Tower", "b1")]
    sys_, user = oracle.reading_messages("Will the move go well?", s, items, srcs, "Anno Vii")
    assert sys_["role"] == "system" and "[2]" in sys_["content"] and "250–350" in sys_["content"]
    u = user["content"]
    assert "Will the move go well?" in u and "Anno Vii" in u
    assert "1. Before" in u and "Hebrew letter Pe" in u and '"Abundance"' in u
    assert "Dignity: ill-dignified" in u
    assert "[1] The Book of Thoth, p. 108 (found for The Tower)" in u


def test_budget_and_journal_notes():
    assert oracle.source_budget(1) == (2, 1100) and oracle.source_budget(10) == (1, 650)
    srcs = [oracle.Source(1, "Book of Thoth", 108, "", "The Tower"),
            oracle.Source(2, "Liber 777", 0, "", "Three of Cups")]
    notes = oracle.notes_text("It falls [1].", srcs, "qwen3:8b")
    assert "Sources:\n[1] Book of Thoth, p. 108" in notes and "Liber 777" not in notes
    assert notes.endswith("(Interpreted by qwen3:8b through Ollama.)")
