"""Tahuti Study: the private web edition of Tahuti.

Everything it shows is baked into the Docker image at build time: your
library (with its full-text index), your deck pictures, the card-by-card
source map, and the Thelemic Day app. Only the journal lives outside the
image, in the /data volume, so rebuilding never loses it.
"""
from __future__ import annotations

import html
import json
import os
import re
import secrets
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

HERE = Path(__file__).resolve().parent
# /app in the image; the repository root when run from a checkout
for _p in Path(__file__).resolve().parents[1:3]:
    if (_p / "tahuti").is_dir():
        sys.path.insert(0, str(_p))
        break
from tahuti import deckimages, oracle  # noqa: E402
from tahuti import chart as astrology  # noqa: E402
from tahuti.cards import BY_ID, DECK, PATHS, SEPHIROTH, dignity  # noqa: E402
from tahuti.journal import Journal, Reading  # noqa: E402
from tahuti.spreads import BY_KEY, SPREADS  # noqa: E402
from tahuti.thelemic import moon_longitude, sun_longitude, thelemic_date  # noqa: E402

LIBRARY = Path(os.environ.get("LIBRARY_DIR", "/srv/library"))
DECK_DIR = Path(os.environ.get("DECK_DIR", "/srv/deck"))
DB_PATH = Path(os.environ.get("INDEX_DB", "/srv/index.sqlite"))
SOURCE_MAP = Path(os.environ.get("SOURCE_MAP", HERE.parent / "sourcemap" / "tahuti-sources.json"))
TZ = ZoneInfo(os.environ.get("TZ", "America/New_York"))
CORE_FOLDER = os.environ.get("CORE_FOLDER", "Thelema & Crowley")

app = FastAPI(title="Tahuti Study", docs_url=None, redoc_url=None)


def db() -> sqlite3.Connection:
    c = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True, check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c


DB = db()
DECK_FILES = deckimages.match_folder(DECK_DIR) if DECK_DIR.is_dir() else {}

# ------------------------------------------------------------- source map
SIGNS = ["Aries", "Taurus", "Gemini", "Cancer", "Leo", "Virgo", "Libra", "Scorpio",
         "Sagittarius", "Capricorn", "Aquarius", "Pisces"]


def map_id(mid: str) -> str:
    """Source-map ids ("atu-07", "02-wands", "knight-cups") to app ids."""
    a, b = mid.split("-", 1)
    if a == "atu":
        return f"atu-{int(b)}"
    if a.isdigit():
        return f"{b}-{int(a)}"
    return f"{b}-{a}"


def _load_map() -> tuple[dict, dict]:
    try:
        m = json.loads(SOURCE_MAP.read_text())
    except (OSError, ValueError):
        return {}, {}
    files = {}
    for key, s in m["sources"].items():
        name = s.get("file")
        if not name:
            continue
        row = DB.execute("SELECT id, fmt FROM books WHERE path LIKE ? ORDER BY length(path) LIMIT 1",
                         ("%" + name,)).fetchone()
        files[key] = dict(s, book_id=row["id"] if row else None)
    return {map_id(c["id"]): c for c in m["cards"]}, files


MAP_CARDS, MAP_SOURCES = _load_map()


def resolved_refs(cid: str) -> list[dict]:
    card = MAP_CARDS.get(cid)
    if not card:
        return []
    out = []
    for r in card["refs"]:
        src = MAP_SOURCES.get(r["source"], {})
        item = {"source": src.get("title", r["source"]), "locator": r["locator"],
                "basis": r.get("basis", ""), "note": r.get("note", ""),
                "printed": r.get("printed_pages"), "book_id": src.get("book_id"),
                "page": (r.get("pdf_pages") or [None])[0]}
        if r.get("verse"):
            item["verse"] = r["verse"]
        out.append(item)
    return out


# ---------------------------------------------------------------- helpers
def card_json(c, brief=False) -> dict:
    d = {"id": c.id, "name": c.name, "arcana": c.arcana, "number": c.number, "suit": c.suit,
         "title": c.title, "element": c.element, "colour": c.colour, "glyph": c.glyph,
         "hebrew": c.hebrew, "image": c.id in DECK_FILES}
    if brief:
        return d
    d.update({"hebrew_name": c.hebrew_name, "path": c.path, "attribution": c.attribution,
              "sephira": c.sephira, "sephira_name": SEPHIROTH[c.sephira - 1] if c.sephira else "",
              "path_between": [SEPHIROTH[i - 1] for i in PATHS[c.path]] if c.path else [],
              "keywords": c.keywords, "meaning": c.meaning, "note": c.note,
              "search": c.search})
    m = MAP_CARDS.get(c.id, {})
    if m.get("zodiac"):
        d["map_zodiac"] = m["zodiac"]
    return d


def fts_query(q: str) -> str:
    """Turn what someone typed into a safe FTS5 query: quoted phrases stay
    phrases, OR/AND/NOT are kept, a trailing * means prefix, other words are
    quoted one by one."""
    parts = re.findall(r'"[^"]+"|\S+', q)
    out = []
    for p in parts:
        if p.startswith('"'):
            out.append('"' + p.strip('"').replace('"', "") + '"')
        elif p in ("OR", "AND", "NOT"):
            out.append(p)
        else:
            w = re.sub(r'[^\w\'*-]', "", p)
            if not w:
                continue
            star = w.endswith("*")
            w = w.rstrip("*").replace('"', "")
            out.append(f'"{w}"' + ("*" if star else ""))
    while out and out[-1] in ("OR", "AND", "NOT"):
        out.pop()
    return " ".join(out)


def search(match: str, limit=30, folder=None, book=None, offset=0) -> list[dict]:
    sql = ("SELECT p.book_id, p.page, snippet(p.pages, 2, char(2), char(3), ' … ', 28) AS snip, "
           "b.title, b.folder, b.fmt, b.path FROM pages p JOIN books b ON b.id = p.book_id "
           "WHERE p.pages MATCH ?")
    args: list = [match]
    if folder:
        sql += " AND b.folder = ?"
        args.append(folder)
    if book:
        sql += " AND p.book_id = ?"
        args.append(book)
    sql += " ORDER BY bm25(p.pages) LIMIT ? OFFSET ?"
    args += [limit, offset]
    try:
        rows = DB.execute(sql, args).fetchall()
    except sqlite3.OperationalError as e:
        raise HTTPException(400, f"Search couldn't be read: {e}")
    return [{"book_id": r["book_id"], "page": r["page"], "title": r["title"],
             "folder": r["folder"], "fmt": r["fmt"],
             "snippet": html.escape(r["snip"]).replace("\x02", "<mark>").replace("\x03", "</mark>")}
            for r in rows]


# -------------------------------------------------------------------- today
DAY_PLANET = ["Moon", "Mars", "Mercury", "Jupiter", "Venus", "Saturn", "Sun"]  # Mon..Sun
CHALDEAN = ["Mars", "Sun", "Venus", "Mercury", "Moon", "Saturn", "Jupiter"]  # from 0° Aries
MAJOR_BY_ATTR = {c.attribution: c for c in DECK if c.arcana == "major"}
SMALL_BY_ATTR = {c.attribution: c for c in DECK if " in " in c.attribution}


@app.get("/api/today")
def today():
    now = datetime.now(TZ)
    short, long = thelemic_date(now)
    d = now.astimezone(timezone.utc).timestamp() / 86400 + 2440587.5 - 2451545.0
    sun, moon = sun_longitude(d), moon_longitude(d)
    decan = int(sun // 10)
    ruler, sign = CHALDEAN[decan % 7], SIGNS[decan // 3]
    planet = DAY_PLANET[now.weekday()]
    picks = [
        ("Ruler of the day", planet, MAJOR_BY_ATTR[planet]),
        ("The Sun's sign", SIGNS[int(sun // 30)], MAJOR_BY_ATTR[SIGNS[int(sun // 30)]]),
        ("The Sun's decan", f"{ruler} in {sign}", SMALL_BY_ATTR[f"{ruler} in {sign}"]),
        ("The Moon's sign", SIGNS[int(moon // 30)], MAJOR_BY_ATTR[SIGNS[int(moon // 30)]]),
    ]
    return {"short": short, "long": long, "sun": sun, "moon": moon,
            "cards": [{"why": w, "what": what, "card": card_json(c, brief=True)}
                      for w, what, c in picks]}


@app.get("/api/chart")
def chart(when: str = "", lat: float | None = None, east: float | None = None,
          system: str = "Placidus"):
    """The sky at a moment (now, or an ISO date and time in this server's time zone)."""
    try:
        t = datetime.fromisoformat(when) if when else datetime.now(TZ)
        t = t if t.tzinfo else t.replace(tzinfo=TZ)
        c = astrology.cast(t, lat, east, system)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"when": t.isoformat(timespec="minutes"), "short": thelemic_date(t)[0],
            "houses": c.houses, "system": c.system, "note": c.note,
            "points": [{"name": p.name, "glyph": p.glyph, "lon": p.lon, "text": p.text,
                        "retrograde": p.retrograde, "house": p.house,
                        "cards": [{"why": w, "card": card_json(k, brief=True)}
                                  for w, k in p.cards]} for p in c.points],
            "aspects": [vars(a) for a in c.aspects]}


# -------------------------------------------------------------------- cards
@app.get("/api/cards")
def cards():
    return [card_json(c, brief=True) for c in DECK]


@app.get("/api/card/{cid}")
def card(cid: str, hits: int = 10, scope: str = "core"):
    c = BY_ID.get(cid)
    if not c:
        raise HTTPException(404, "No such card")
    d = card_json(c)
    d["refs"] = resolved_refs(cid)
    q = " OR ".join(f'"{t}"' for t in c.search if t)
    d["passages"] = search(q, limit=hits, folder=CORE_FOLDER if scope == "core" else None)
    return d


@app.get("/api/spreads")
def spreads():
    return [{"key": s.key, "name": s.name, "about": s.about, "dignities": s.dignities,
             "positions": [{"label": a, "meaning": b, "x": x, "y": y} for a, b, x, y in s.positions]}
            for s in SPREADS]


@app.get("/api/draw")
def draw(spread: str = "three"):
    s = BY_KEY.get(spread)
    if not s:
        raise HTTPException(404, "No such spread")
    deck = list(DECK)
    secrets.SystemRandom().shuffle(deck)
    picked = deck[:len(s.positions)]
    out = []
    for i, c in enumerate(picked):
        item = {"card": card_json(c, brief=True)}
        if s.dignities:
            left = picked[i - 1] if i > 0 else None
            right = picked[i + 1] if i + 1 < len(picked) else None
            item["dignity"] = dignity(c, left, right)
        out.append(item)
    return {"spread": spread, "cards": out, "thelemic": thelemic_date(datetime.now(TZ))[0]}


@app.get("/deck/{key}")
def deck_image(key: str):
    key = key.rsplit(".", 1)[0]
    name = DECK_FILES.get(key)
    if not name:
        raise HTTPException(404)
    return FileResponse(DECK_DIR / name, headers={"Cache-Control": "max-age=86400"})


# ------------------------------------------------------------------ library
@app.get("/api/folders")
def folders():
    rows = DB.execute("SELECT folder, count(*) n, sum(indexed) s FROM books GROUP BY folder "
                      "ORDER BY folder").fetchall()
    return [{"folder": r["folder"] or "(top level)", "books": r["n"], "searchable": r["s"]}
            for r in rows]


@app.get("/api/books")
def books(folder: str = "", q: str = ""):
    sql = "SELECT id, path, title, folder, fmt, pages, indexed, kind, size, note FROM books WHERE 1"
    args: list = []
    if folder:
        sql += " AND folder = ?"
        args.append("" if folder == "(top level)" else folder)
    if q:
        sql += " AND (title LIKE ? OR path LIKE ?)"
        args += [f"%{q}%", f"%{q}%"]
    sql += " ORDER BY path COLLATE NOCASE LIMIT 2000"
    return [dict(r) for r in DB.execute(sql, args).fetchall()]


@app.get("/api/search")
def api_search(q: str = Query(..., min_length=1), folder: str = "", book: str = "",
               offset: int = 0):
    m = fts_query(q)
    if not m:
        return []
    return search(m, limit=40, folder=folder or None, book=book or None, offset=offset)


@app.get("/api/book/{bid}")
def book(bid: str):
    r = DB.execute("SELECT * FROM books WHERE id=?", (bid,)).fetchone()
    if not r:
        raise HTTPException(404)
    return dict(r)


@app.get("/api/book/{bid}/page/{n}")
def book_page(bid: str, n: int):
    r = DB.execute("SELECT text FROM pages WHERE book_id=? AND page=?", (bid, n)).fetchone()
    b = DB.execute("SELECT title, pages, fmt FROM books WHERE id=?", (bid,)).fetchone()
    if not b:
        raise HTTPException(404)
    return {"title": b["title"], "pages": b["pages"], "fmt": b["fmt"], "page": n,
            "text": r["text"] if r else ""}


@app.get("/files/{bid}")
def file(bid: str):
    r = DB.execute("SELECT path, fmt FROM books WHERE id=?", (bid,)).fetchone()
    if not r:
        raise HTTPException(404)
    p = (LIBRARY / r["path"]).resolve()
    if LIBRARY.resolve() not in p.parents:
        raise HTTPException(404)
    inline = r["fmt"] in ("pdf", "jpg", "jpeg", "png", "gif", "txt", "html", "htm")
    return FileResponse(p, content_disposition_type="inline" if inline else "attachment",
                        filename=p.name)


# --------------------------------------------------------------- Liber AL
ROMAN = {1: "I", 2: "II", 3: "III"}


@app.get("/api/al/{ch}/{v}")
def al(ch: int, v: int):
    r = DB.execute("SELECT text, book_id FROM al WHERE ch=? AND v=?", (ch, v)).fetchone()
    if not r:
        raise HTTPException(404, "That verse isn't in the library's copy of Liber AL")
    words = re.findall(r"[A-Za-z']+", r["text"])
    hits = []
    # passages that quote the verse: its longest run of 5 words, as a phrase
    if len(words) >= 5:
        phrase = " ".join(words[:6])
        hits = [h for h in search(f'"{phrase}"', limit=25) if h["book_id"] != r["book_id"]]
    # passages that cite it by number, e.g. "I:57", "AL I. 57"
    cite = search(f'"{ROMAN[ch]} {v}" OR "{ch} {v}"', limit=60)
    pat = re.compile(rf"(?<![A-Za-z0-9]){ROMAN[ch]}\s*[.:,]\s*{v}(?!\d)|(?<!\d){ch}\s*:\s*{v}(?!\d)")
    for h in cite:
        plain = re.sub(r"</?mark>", "", h["snippet"])
        if pat.search(plain) and h["book_id"] != r["book_id"] and not any(h["book_id"] == x["book_id"] and h["page"] == x["page"]
                                         for x in hits):
            hits.append(h)
    cards = [{"id": cid, "name": BY_ID[cid].name} for cid, m in MAP_CARDS.items()
             if any(ref.get("verse") == f"{ch}:{v}" for ref in m["refs"])]
    return {"ch": ch, "v": v, "ref": f"{ROMAN[ch]}:{v}", "text": r["text"],
            "book_id": r["book_id"], "passages": hits[:40], "cards": cards}


@app.get("/api/al")
def al_all():
    return [dict(r) for r in DB.execute("SELECT ch, v, text FROM al ORDER BY ch, v")]


# ----------------------------------------------------------------- journal
class NewReading(BaseModel):
    question: str = ""
    spread: str
    cards: list[str]
    notes: str = ""


class Notes(BaseModel):
    notes: str


@app.get("/api/journal")
def journal():
    return [r.__dict__ for r in Journal().readings]


@app.post("/api/journal")
def journal_add(r: NewReading):
    now = datetime.now(TZ)
    j = Journal()
    rd = Reading(time=now.isoformat(timespec="minutes"), thelemic=thelemic_date(now)[0],
                 question=r.question, spread=r.spread, cards=r.cards, notes=r.notes)
    j.add(rd)
    return rd.__dict__


@app.put("/api/journal/{rid}")
def journal_notes(rid: str, n: Notes):
    j = Journal()
    for r in j.readings:
        if r.id == rid:
            r.notes = n.notes
            j.save()
            return r.__dict__
    raise HTTPException(404)


@app.delete("/api/journal/{rid}")
def journal_delete(rid: str):
    Journal().delete(rid)
    return {"ok": True}


# ------------------------------------------------------- AI interpretation
# Optional: a reading interpreted by a local model through Ollama, grounded in
# passages from the library. Hidden in the front end when Ollama isn't running.
OLLAMA = oracle.Ollama()


class AiReading(BaseModel):
    spread: str
    cards: list[str]
    question: str = ""
    model: str = ""


def study_sources(picked: list) -> list[oracle.Source]:
    """For each card: the pages the source map points to, then the best
    full-text matches in the core folder, as excerpts around the card's name."""
    per, width = oracle.source_budget(len(picked))
    out: list[oracle.Source] = []
    seen: set = set()
    for c in picked:
        terms = [t for t in c.search if t] or [c.name]
        cands = [(r["book_id"], r["page"]) for r in resolved_refs(c.id)
                 if r.get("book_id") and r.get("page")]
        try:
            q = " OR ".join(f'"{t}"' for t in terms)
            cands += [(h["book_id"], h["page"]) for h in search(q, limit=6, folder=CORE_FOLDER)]
        except HTTPException:
            pass
        got = 0
        for bid, page in cands:
            if got >= per:
                break
            if (bid, page) in seen:
                continue
            row = DB.execute("SELECT p.text, b.title FROM pages p JOIN books b ON b.id = p.book_id "
                             "WHERE p.book_id = ? AND p.page = ?", (bid, page)).fetchone()
            if not row or len((row["text"] or "").strip()) < 80:
                continue
            seen.add((bid, page))
            got += 1
            out.append(oracle.Source(len(out) + 1, row["title"], page,
                                     oracle.excerpt(row["text"], terms, width), c.name, bid))
    return out


@app.get("/api/ai/status")
def ai_status():
    return OLLAMA.status()


@app.post("/api/ai/reading")
def ai_reading(r: AiReading):
    s = BY_KEY.get(r.spread)
    if not s:
        raise HTTPException(404, "No such spread")
    picked = [BY_ID.get(cid) for cid in r.cards]
    if not picked or None in picked or len(picked) != len(s.positions):
        raise HTTPException(400, "Those cards don't fit that spread")
    st = OLLAMA.status()
    model = OLLAMA.pick(st["models"], r.model)
    if not model:
        raise HTTPException(503, f"Ollama isn't reachable at {OLLAMA.url}, or has no chat models")
    items = []
    for i, c in enumerate(picked):
        d = None
        if s.dignities:
            d = dignity(c, picked[i - 1] if i > 0 else None,
                        picked[i + 1] if i + 1 < len(picked) else None)
        label, meaning = s.positions[i][0], s.positions[i][1]
        items.append({"card": c, "label": label, "meaning": meaning, "dignity": d})
    sources = study_sources(picked)
    msgs = oracle.reading_messages(r.question, s, items, sources, thelemic_date(datetime.now(TZ))[0])

    def stream():
        yield json.dumps({"model": model, "sources": [x.as_dict() for x in sources]}) + "\n"
        try:
            for piece in OLLAMA.chat_stream(msgs, model):
                yield json.dumps({"t": piece}) + "\n"
        except oracle.OllamaError as e:
            yield json.dumps({"error": str(e)}) + "\n"
        yield json.dumps({"done": True}) + "\n"

    return StreamingResponse(stream(), media_type="application/x-ndjson",
                             headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})


@app.get("/api/status")
def status():
    n = DB.execute("SELECT count(*), sum(indexed) FROM books").fetchone()
    return {"books": n[0], "searchable": n[1] or 0, "deck_images": len(DECK_FILES), "deck_back": "back" in DECK_FILES,
            "liber_al": DB.execute("SELECT count(*) FROM al").fetchone()[0],
            "source_map": len(MAP_CARDS),
            "map_files_found": {k: bool(v.get("book_id")) for k, v in MAP_SOURCES.items()},
            "thelemic_day": (HERE / "static" / "day" / "index.html").exists()}


@app.get("/day")
def day_redirect():
    return RedirectResponse("/day/")


app.mount("/", StaticFiles(directory=HERE / "static", html=True), name="static")


@app.exception_handler(sqlite3.Error)
def sqlite_error(_, e):
    return JSONResponse({"detail": str(e)}, status_code=500)
