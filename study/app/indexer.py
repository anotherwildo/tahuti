"""Build the study library's full-text index (runs once, inside `docker build`).

Walks LIBRARY_DIR, pulls the text out of every PDF, EPUB, HTML, text and
Word file, and writes a SQLite database with an FTS5 table of pages:

    books(id, path, title, folder, fmt, pages, indexed, kind)
    pages(book_id, page, text)          -- FTS5, porter stemming
    al(ch, v, text)                     -- Liber AL verses, if a copy is found

PDF pages are real page numbers in the file, so the reader can open the PDF
at that page. EPUB/HTML/text have no pages; they are cut into sections of
about 3,000 characters and numbered from 1.

Scanned PDFs: if a PDF's text layer is missing or unreadable (a scan whose
OCR came out as nonsense, often because the pages are sideways), the build
can OCR it again with OCRmyPDF, which also turns sideways pages upright.
OCR_MODE chooses which PDFs get that:
    garbled  (default) only PDFs whose text layer is nonsense
    scanned  those, and PDFs with no text at all (can take hours)
    none     never
Files that still have no text are listed but not searchable.
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import zipfile
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

# /app in the image; the repository root when run from a checkout
for _p in Path(__file__).resolve().parents[1:3]:
    if (_p / "tahuti").is_dir():
        sys.path.insert(0, str(_p))
        break
from tahuti import library as tl  # noqa: E402

LIBRARY = Path(os.environ.get("LIBRARY_DIR", "/srv/library"))
DB = Path(os.environ.get("INDEX_DB", "/srv/index.sqlite"))
TEXT_FMTS = {".pdf", ".epub", ".html", ".htm", ".xhtml", ".txt", ".md", ".docx"}
LISTED_FMTS = TEXT_FMTS | {".mobi", ".azw", ".azw3", ".doc", ".djvu", ".rtf", ".odt", ".cbz",
                           ".cbr", ".jpg", ".jpeg", ".png", ".gif"}
SECTION = 3000
OCR_MODE = os.environ.get("OCR_MODE", "garbled")
COMMON = set("the of and to a in is that it as be this by with for his which are not on or but "
             "he from all its we at an one was have".split())


def book_id(rel: str) -> str:
    return hashlib.sha1(rel.encode()).hexdigest()[:12]


def title_of(p: Path) -> str:
    t = re.sub(r"[_]+", " ", p.stem)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def chunks(text: str) -> list[str]:
    text = re.sub(r"\n{3,}", "\n\n", text)
    out, cur = [], ""
    for para in text.split("\n\n"):
        if len(cur) + len(para) > SECTION and cur:
            out.append(cur)
            cur = ""
        cur += para + "\n\n"
    if cur.strip():
        out.append(cur)
    return out


def docx_text(p: Path) -> str:
    with zipfile.ZipFile(p) as z:
        xml = z.read("word/document.xml").decode("utf-8", "replace")
    xml = re.sub(r"</w:p>", "\n\n", xml)
    return tl.html_to_text(re.sub(r"<[^>]+>", "", xml))


def extract_pages(path: str) -> tuple[list[str], str]:
    """Return (pages, error)."""
    p = Path(path)
    ext = p.suffix.lower()
    try:
        if ext == ".pdf":
            pages, err = pdf_pages(p)
            quality = text_quality(pages)
            want = (quality == "garbled" and OCR_MODE in ("garbled", "scanned")
                    or quality == "none" and OCR_MODE == "scanned")
            if want and shutil.which("ocrmypdf"):
                with tempfile.TemporaryDirectory() as tmp:
                    out = Path(tmp) / "ocr.pdf"
                    r = subprocess.run(["ocrmypdf", "--force-ocr", "--rotate-pages", "-j", "1",
                                        "--output-type", "pdf", "--optimize", "0", "-q",
                                        str(p), str(out)], capture_output=True, text=True,
                                       timeout=6 * 3600)
                    if r.returncode == 0:
                        new, err2 = pdf_pages(out)
                        if text_quality(new) == "good":
                            return new, "re-read with OCR"
            return pages, err or ("" if quality == "good" else f"text layer {quality}")
        if ext == ".epub":
            return chunks(tl.epub_to_text(p)), ""
        if ext in (".html", ".htm", ".xhtml"):
            return chunks(tl.html_to_text(p.read_text(encoding="utf-8", errors="replace"))), ""
        if ext in (".txt", ".md"):
            return chunks(p.read_text(encoding="utf-8", errors="replace")), ""
        if ext == ".docx":
            return chunks(docx_text(p)), ""
    except Exception as e:  # a damaged file must not stop the build
        return [], f"{type(e).__name__}: {e}"[:200]
    return [], "format not indexed"


def pdf_pages(p: Path) -> tuple[list[str], str]:
    r = subprocess.run(["pdftotext", "-enc", "UTF-8", str(p), "-"],
                       capture_output=True, text=True, timeout=600)
    pages = r.stdout.split("\f")
    if pages and not pages[-1].strip():
        pages.pop()
    return pages, ("" if r.returncode == 0 else r.stderr.strip()[:200])


def text_quality(pages: list[str]) -> str:
    """"good", "garbled" (a text layer that isn't words) or "none"."""
    words = re.findall(r"[a-z]+", " ".join(pages[:60]).lower())
    if len(words) < max(50, 15 * min(len(pages), 60)):
        return "none"
    return "good" if sum(w in COMMON for w in words) / len(words) >= 0.12 else "garbled"


def clean(t: str) -> str:
    t = re.sub(r"-\n(\w)", r"\1", t)
    return re.sub(r"[ \t]+", " ", t).strip()


def main() -> int:
    t0 = time.time()
    files = sorted(p for p in LIBRARY.rglob("*") if p.is_file()
                   and p.suffix.lower() in LISTED_FMTS and not p.name.startswith("."))
    DB.unlink(missing_ok=True)
    db = sqlite3.connect(DB)
    db.executescript("""
        CREATE TABLE books(id TEXT PRIMARY KEY, path TEXT, title TEXT, folder TEXT, fmt TEXT,
                           pages INTEGER, indexed INTEGER, kind TEXT, size INTEGER, note TEXT);
        CREATE VIRTUAL TABLE pages USING fts5(book_id UNINDEXED, page UNINDEXED, text,
                                              tokenize='porter unicode61 remove_diacritics 2');
        CREATE TABLE al(ch INTEGER, v INTEGER, text TEXT, book_id TEXT, PRIMARY KEY(ch, v));
    """)
    rows = {}
    for p in files:
        rel = p.relative_to(LIBRARY).as_posix()
        rows[str(p)] = (book_id(rel), rel, title_of(p), rel.split("/")[0] if "/" in rel else "",
                        p.suffix.lower().lstrip("."), p.stat().st_size)
    todo = [f for f in rows if Path(f).suffix.lower() in TEXT_FMTS]
    print(f"{len(files)} files, {len(todo)} to index", flush=True)
    done = 0
    al_found = None
    with ProcessPoolExecutor(max_workers=max(2, os.cpu_count() or 2)) as ex:
        futs = {ex.submit(extract_pages, f): f for f in todo}
        for fut in as_completed(futs):
            f = futs[fut]
            bid, rel, title, folder, fmt, size = rows.pop(f)
            pages, err = fut.result()
            if fmt == "pdf":
                indexed = 1 if text_quality(pages) == "good" else 0
            else:
                indexed = 1 if any(x.strip() for x in pages) else 0
            kind = ""
            full = "\f".join(pages)
            if pages and tl.looks_like_liber_al(full) and len(full) < 200_000:
                v = tl.parse_liber_al(full)
                if len(v) > 150 and (al_found is None or len(v) > al_found[1]):
                    al_found = (bid, len(v), v)
                    kind = "liber-al"
            note = err or ("" if indexed else "no readable text")
            db.execute("INSERT INTO books VALUES(?,?,?,?,?,?,?,?,?,?)",
                       (bid, rel, title, folder, fmt, len(pages), indexed, kind, size, note))
            if indexed:
                db.executemany("INSERT INTO pages VALUES(?,?,?)",
                               [(bid, i + 1, clean(t)) for i, t in enumerate(pages) if t.strip()])
            done += 1
            if done % 50 == 0:
                db.commit()
                print(f"  {done}/{len(todo)}  {time.time() - t0:.0f}s", flush=True)
    for f, (bid, rel, title, folder, fmt, size) in rows.items():  # listed only
        db.execute("INSERT INTO books VALUES(?,?,?,?,?,?,?,?,?,?)",
                   (bid, rel, title, folder, fmt, 0, 0, "", size, "not searchable"))
    if al_found:
        bid, _, verses = al_found
        db.executemany("INSERT INTO al VALUES(?,?,?,?)",
                       [(c, v, t, bid) for (c, v), t in sorted(verses.items())])
        db.execute("UPDATE books SET kind='liber-al' WHERE id=?", (bid,))
    db.execute("INSERT INTO pages(pages) VALUES('optimize')")
    db.commit()
    n = db.execute("SELECT count(*), sum(indexed) FROM books").fetchone()
    print(f"indexed {n[1]} of {n[0]} files in {time.time() - t0:.0f}s"
          + (f"; Liber AL: {al_found[1]} verses" if al_found else "; no Liber AL found"))
    db.execute("VACUUM")
    db.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
