"""Readings with a local AI model, through Ollama.

This is optional. Every feature that uses it hides itself when Ollama isn't
running, and nothing is sent anywhere except the Ollama server it points at,
which by default is this computer.

Settings come from the environment:

    OLLAMA_URL     the Ollama server (default http://127.0.0.1:11434)
    TAHUTI_MODEL   the model to use (default: the first of PREFERRED that
                   you have pulled, otherwise your first chat model)

Only the standard library is used, so the desktop app gains no dependencies.
"""
from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Iterable, Iterator

DEFAULT_URL = "http://127.0.0.1:11434"
# Tried in order; a bare name matches any tag of it ("qwen3" matches "qwen3:8b").
PREFERRED = ("qwen3:8b", "qwen3:4b", "qwen3", "llama3.1", "llama3.2", "gemma3", "mistral")
# Context window. Bigger costs video memory; 8192 suits a 6 GB card with an 8B model.
NUM_CTX = int(os.environ.get("TAHUTI_NUM_CTX", "8192"))


class OllamaError(RuntimeError):
    pass


def _is_chat_model(name: str) -> bool:
    return "embed" not in name.lower()


class Ollama:
    def __init__(self, url: str | None = None, model: str | None = None, timeout: float = 4):
        self.url = (url or os.environ.get("OLLAMA_URL") or DEFAULT_URL).rstrip("/")
        self.model = model if model is not None else os.environ.get("TAHUTI_MODEL", "")
        self.timeout = timeout

    # ------------------------------------------------------------ plumbing
    def _open(self, path: str, body: dict | None = None, timeout: float | None = None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(self.url + path, data=data,
                                     headers={"Content-Type": "application/json"})
        return urllib.request.urlopen(req, timeout=timeout or self.timeout)

    # -------------------------------------------------------------- status
    def models(self) -> list[str]:
        """Chat models on the server; an empty list if it can't be reached."""
        try:
            with self._open("/api/tags") as r:
                names = [m["name"] for m in json.load(r).get("models", [])]
        except (OSError, ValueError, KeyError, TypeError):
            return []
        return [n for n in names if _is_chat_model(n)]

    def pick(self, models: list[str], wanted: str = "") -> str:
        """The model to use: `wanted` or the configured one if present, else a
        preferred one, else the first. "" if there are none."""
        for w in (wanted, self.model):
            if w:
                for m in models:
                    if m == w or m == f"{w}:latest":
                        return m
        for p in PREFERRED:
            for m in models:
                if m == p or m.startswith(p + ":"):
                    return m
        return models[0] if models else ""

    def status(self) -> dict:
        models = self.models()
        model = self.pick(models)
        return {"available": bool(model), "url": self.url, "model": model, "models": models}

    # ---------------------------------------------------------------- chat
    def chat_stream(self, messages: list[dict], model: str, temperature: float = 0.7,
                    think: bool = False) -> Iterator[str]:
        """Yield the reply a piece at a time. Raises OllamaError on failure."""
        body = {"model": model, "messages": messages, "stream": True, "think": think,
                "options": {"num_ctx": NUM_CTX, "temperature": temperature}}
        try:
            resp = self._open("/api/chat", body, timeout=300)
        except urllib.error.HTTPError as e:
            detail = _error_text(e)
            if "think" in detail.lower():       # a model that can't switch thinking
                body.pop("think")
                try:
                    resp = self._open("/api/chat", body, timeout=300)
                except urllib.error.HTTPError as e2:
                    raise OllamaError(_error_text(e2)) from None
                except OSError as e2:
                    raise OllamaError(f"Couldn't reach Ollama at {self.url}: {e2}") from None
            else:
                raise OllamaError(detail) from None
        except OSError as e:
            raise OllamaError(f"Couldn't reach Ollama at {self.url}: {e}") from None
        hide = ThinkFilter()
        with resp:
            for line in resp:
                if not line.strip():
                    continue
                try:
                    msg = json.loads(line)
                except ValueError:
                    continue
                if msg.get("error"):
                    raise OllamaError(str(msg["error"]))
                text = hide.feed((msg.get("message") or {}).get("content", ""))
                if text:
                    yield text
                if msg.get("done"):
                    break


def _error_text(e: urllib.error.HTTPError) -> str:
    try:
        return json.loads(e.read()).get("error") or f"Ollama said {e.code}"
    except (ValueError, OSError, AttributeError):
        return f"Ollama said {e.code}"


class ThinkFilter:
    """Drops <think>…</think> blocks that some models write into the reply."""

    def __init__(self):
        self.inside = False
        self.buf = ""

    def feed(self, text: str) -> str:
        self.buf += text
        out = []
        while self.buf:
            tag = "</think>" if self.inside else "<think>"
            i = self.buf.find(tag)
            if i >= 0:
                if not self.inside:
                    out.append(self.buf[:i])
                self.buf = self.buf[i + len(tag):]
                self.inside = not self.inside
                continue
            # keep a possible partial tag for the next piece
            keep = 0
            for k in range(min(len(tag) - 1, len(self.buf)), 0, -1):
                if tag.startswith(self.buf[-k:]):
                    keep = k
                    break
            if not self.inside:
                out.append(self.buf[:len(self.buf) - keep])
            self.buf = self.buf[len(self.buf) - keep:] if keep else ""
            break
        return "".join(out)


# ------------------------------------------------------------- sources
@dataclass
class Source:
    """A passage from the querent's own books, given to the model to cite."""
    n: int
    title: str
    page: int
    text: str
    card: str            # the card it was found for
    book_id: str = ""
    index: int = -1      # desktop library: passage index, for opening it

    def as_dict(self) -> dict:
        return dict(self.__dict__)


def source_budget(n_cards: int) -> tuple[int, int]:
    """(passages per card, characters per passage) that fit the context."""
    if n_cards <= 3:
        return 2, 1100
    if n_cards <= 5:
        return 2, 800
    return 1, 650


def excerpt(text: str, terms: Iterable[str], width: int) -> str:
    """About `width` characters of `text` around the first of `terms`, on
    word boundaries; the start of the text if none of them appear."""
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= width:
        return text
    at = -1
    for t in terms:
        if not t:
            continue
        m = re.search(rf"(?i)(?<!\w){re.escape(t)}(?!\w)", text)
        if m and (at < 0 or m.start() < at):
            at = m.start()
    start = max(0, (at if at >= 0 else 0) - width // 3)
    end = min(len(text), start + width)
    start = max(0, end - width)
    if start > 0:
        sp = text.find(" ", start)
        start = sp + 1 if 0 <= sp < start + 40 else start
    if end < len(text):
        sp = text.rfind(" ", start, end)
        end = sp if sp > start + width // 2 else end
    return ("… " if start > 0 else "") + text[start:end].strip() + (" …" if end < len(text) else "")


# -------------------------------------------------------------- prompt
SYSTEM = """You are a reader of the Thoth tarot in the tradition of Aleister Crowley's \
Book of Thoth, Liber 777 and the Holy Books of Thelema. You are giving a reading to the \
querent, who has drawn the cards below.

How to read:
- Read the cards as one connected answer to the question: go through the positions in \
order, then end with a short synthesis of what the whole spread says.
- Respect the Thoth conventions: there are no reversed cards; where an elemental dignity \
is given, a well-dignified card shows its force strongly and an ill-dignified one its \
difficult or weakened side.
- Ground what you say in the numbered passages from the querent's own books. Cite them \
like [2] where they support a point. Quote only words that actually appear in a passage, \
and never invent quotations, titles or page numbers. Some passages are OCR text with \
errors; read past those.
- Where the passages don't help, rely on each card's meaning and correspondences as given.
- Write plainly and directly to the querent, in a few short paragraphs, without headings \
or disclaimers about tarot. About {words} words."""


def _card_lines(card) -> str:
    bits = [f"{card.name}"]
    if card.arcana == "major":
        bits.append(f"Atu {card.number}; Hebrew letter {card.hebrew_name}; path {card.path}; "
                    f"attribution {card.attribution}")
    else:
        if card.title:
            bits.append(f'Thoth title "{card.title}"')
        if card.attribution:
            bits.append(f"attribution {card.attribution}")
        bits.append(f"element {card.element}")
    out = "; ".join(bits)
    if card.keywords:
        out += f"\n   Keywords: {', '.join(card.keywords)}"
    if card.meaning:
        out += f"\n   Meaning: {card.meaning}"
    if card.note:
        out += f"\n   Note: {card.note}"
    return out


def reading_messages(question: str, spread, items: list[dict], sources: list[Source],
                     thelemic: str = "") -> list[dict]:
    """Chat messages for interpreting a reading.

    items: one dict per card in spread order, with keys "card" (a Card),
    "label" and "meaning" (of its position) and "dignity" ((verdict, why) or None).
    """
    words = "250–350" if len(items) <= 3 else "350–500" if len(items) <= 5 else "500–700"
    lines = [f"Spread: {spread.name}. {spread.about}"]
    if thelemic:
        lines.append(f"Date: {thelemic}")
    lines.append(f"Question: {question.strip() or '(none given; read it as guidance for now)'}")
    lines.append("")
    lines.append("The cards, in order:")
    for i, it in enumerate(items, 1):
        lines.append(f"{i}. {it['label']} ({it['meaning']}): {_card_lines(it['card'])}")
        d = it.get("dignity")
        if d and d[0] != "neutral":
            lines.append(f"   Dignity: {d[0]}. {d[1]}")
    lines.append("")
    if sources:
        lines.append("Passages from the querent's books:")
        for s in sources:
            where = f", p. {s.page}" if s.page else ""
            lines.append(f"[{s.n}] {s.title}{where} (found for {s.card}): {s.text}")
        lines.append("")
        lines.append("Now give the reading. For each card, cite at least one of the passages "
                     "above by its number in square brackets, like [1], right after the point "
                     "it supports.")
    else:
        lines.append("(No passages from the querent's books were found for these cards.)")
    return [{"role": "system", "content": SYSTEM.format(words=words)},
            {"role": "user", "content": "\n".join(lines)}]


def notes_text(text: str, sources: list[dict] | list[Source], model: str = "") -> str:
    """The interpretation as plain text for the journal, with its sources."""
    out = [text.strip()]
    srcs = [s.as_dict() if isinstance(s, Source) else s for s in sources]
    cited = {int(n) for n in re.findall(r"\[(\d+)\]", text)}
    used = [s for s in srcs if s["n"] in cited]
    if used:
        out.append("")
        out.append("Sources:")
        out += [f"[{s['n']}] {s['title']}" + (f", p. {s['page']}" if s.get("page") else "")
                for s in used]
    if model:
        out += ["", f"(Interpreted by {model} through Ollama.)"]
    return "\n".join(out)
