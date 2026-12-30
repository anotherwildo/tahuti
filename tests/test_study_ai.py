"""Tahuti Study's AI endpoints, against a small index and the fake Ollama."""
import importlib
import json
import sqlite3
import sys
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
from fastapi.testclient import TestClient  # noqa: E402

from test_oracle import FakeOllama, server  # noqa: E402,F401

ROOT = Path(__file__).resolve().parents[1]

PAGES = {
    1: "Atu XVI. The Tower. This card represents the destruction of the old by fire; "
       "the Eye of Horus opens over the ruin, and what was false is cast down. " * 3,
    2: "The Three of Cups is called Abundance. Mercury in Cancer: the fulfilment of love, "
       "though there is a warning against taking it for granted. " * 3,
    3: "The Three of Swords, Sorrow. Saturn in Libra; melancholy and the brooding of the "
       "Great Mother, Binah, upon the world. " * 3,
    4: "too short",
}


@pytest.fixture
def study(tmp_path, monkeypatch, server):  # noqa: F811
    db = tmp_path / "index.sqlite"
    c = sqlite3.connect(db)
    c.executescript("""
        CREATE TABLE books(id TEXT PRIMARY KEY, path TEXT, title TEXT, folder TEXT, fmt TEXT,
                           pages INTEGER, indexed INTEGER, kind TEXT, size INTEGER, note TEXT);
        CREATE VIRTUAL TABLE pages USING fts5(book_id UNINDEXED, page UNINDEXED, text,
                                              tokenize='porter unicode61 remove_diacritics 2');
        CREATE TABLE al(ch INTEGER, v INTEGER, text TEXT, book_id TEXT, PRIMARY KEY(ch, v));""")
    c.execute("INSERT INTO books VALUES ('b1', 'Thelema & Crowley/thoth.pdf', 'The Book of Thoth',"
              " 'Thelema & Crowley', 'pdf', 4, 1, '', 1, '')")
    c.executemany("INSERT INTO pages VALUES ('b1', ?, ?)", PAGES.items())
    c.commit()
    c.close()
    monkeypatch.setenv("INDEX_DB", str(db))
    monkeypatch.setenv("DECK_DIR", str(tmp_path / "nodeck"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    monkeypatch.setenv("OLLAMA_URL", server)
    monkeypatch.setenv("TAHUTI_MODEL", "")
    sys.path.insert(0, str(ROOT / "study" / "app"))
    sys.modules.pop("server", None)
    mod = importlib.import_module("server")
    yield TestClient(mod.app), mod
    sys.path.remove(str(ROOT / "study" / "app"))
    sys.modules.pop("server", None)


def lines(resp):
    return [json.loads(x) for x in resp.text.splitlines() if x.strip()]


def test_status(study):
    client, _ = study
    st = client.get("/api/ai/status").json()
    assert st["available"] and st["model"] == "qwen3:8b"


def test_reading_streams_sources_then_text(study):
    client, _ = study
    r = client.post("/api/ai/reading", json={"spread": "three", "question": "Work?",
                                             "cards": ["atu-16", "cups-3", "swords-3"]})
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/x-ndjson")
    msgs = lines(r)
    head = msgs[0]
    assert head["model"] == "qwen3:8b"
    found = {s["card"]: s for s in head["sources"]}
    assert set(found) == {"The Tower", "Three of Cups", "Three of Swords"}
    assert found["The Tower"]["page"] == 1 and found["The Tower"]["title"] == "The Book of Thoth"
    assert all(s["n"] == i + 1 for i, s in enumerate(head["sources"]))
    assert "".join(m.get("t", "") for m in msgs) == "The Tower falls [1]."
    assert msgs[-1] == {"done": True}
    # what the model was asked: the cards, the question and the numbered passages
    asked = FakeOllama.seen[-1]["messages"][1]["content"]
    assert "Question: Work?" in asked and "[1] The Book of Thoth, p. 1" in asked
    assert "Dignity:" in asked or "neutral" not in asked


def test_model_choice_and_errors(study):
    client, _ = study
    r = client.post("/api/ai/reading", json={"spread": "one", "cards": ["atu-0"],
                                             "model": "llama3.2"})
    assert lines(r)[0]["model"] == "llama3.2:latest"
    assert client.post("/api/ai/reading", json={"spread": "three", "cards": ["atu-0"]}).status_code == 400
    assert client.post("/api/ai/reading", json={"spread": "nope", "cards": []}).status_code == 404
    r = client.post("/api/ai/reading", json={"spread": "one", "cards": ["atu-0"], "model": "broken"})
    # "broken" isn't on the server, so the preferred model is used instead
    assert lines(r)[0]["model"] == "qwen3:8b"


def test_reading_when_ollama_is_down(study):
    client, mod = study
    mod.OLLAMA.url = "http://127.0.0.1:9"
    assert client.get("/api/ai/status").json()["available"] is False
    r = client.post("/api/ai/reading", json={"spread": "one", "cards": ["atu-0"]})
    assert r.status_code == 503


def test_the_sky_now_and_at_a_given_moment(study):
    study = study[0]
    now = study.get("/api/chart").json()
    assert len(now["points"]) == 12 and not now["houses"]
    c = study.get("/api/chart", params={"when": "2000-01-01T12:00:00+00:00", "lat": 33.7,
                                        "east": -84.1}).json()
    assert c["points"][0]["text"].startswith("10°") and "Capricorn" in c["points"][0]["text"]
    assert c["system"] == "Placidus" and len(c["houses"]) == 12
    assert study.get("/api/chart", params={"when": "yesterday"}).status_code == 400
    assert study.get("/api/chart", params={"lat": 95, "east": 0}).status_code == 400
