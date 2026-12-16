"""Your own copies of Crowley's books: import, search, and Liber AL verses.

Imported books are converted to plain text and kept only on your computer
(~/.local/share/tahuti/library). Nothing is uploaded or shared.
"""
from __future__ import annotations

import html.parser
import json
import os
import re
import shutil
import subprocess
import zipfile
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree


def library_dir() -> Path:
    base = Path(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"))
    p = base / "tahuti" / "library"
    p.mkdir(parents=True, exist_ok=True)
    return p


# ------------------------------------------------------------ extraction
class _Text(html.parser.HTMLParser):
    BLOCK = {"p", "div", "br", "h1", "h2", "h3", "h4", "h5", "h6", "li", "tr", "blockquote",
             "section", "pre"}

    def __init__(self):
        super().__init__()
        self.parts: list[str] = []
        self.skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "head"):
            self.skip += 1
        if tag in self.BLOCK:
            self.parts.append("\n\n")

    def handle_endtag(self, tag):
        if tag in ("script", "style", "head") and self.skip:
            self.skip -= 1
        if tag in self.BLOCK:
            self.parts.append("\n\n")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def html_to_text(markup: str) -> str:
    p = _Text()
    p.feed(markup)
    text = "".join(p.parts)
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    return re.sub(r"\n\s*\n\s*(\n\s*)+", "\n\n", text).strip()


def epub_to_text(path: Path) -> str:
    with zipfile.ZipFile(path) as z:
        container = ElementTree.fromstring(z.read("META-INF/container.xml"))
        ns = {"c": "urn:oasis:names:tc:opendocument:xmlns:container"}
        opf_path = container.find(".//c:rootfile", ns).attrib["full-path"]
        opf = ElementTree.fromstring(z.read(opf_path))
        base = opf_path.rsplit("/", 1)[0] + "/" if "/" in opf_path else ""
        o = {"o": "http://www.idpf.org/2007/opf"}
        items = {i.attrib["id"]: i.attrib["href"] for i in opf.findall(".//o:manifest/o:item", o)}
        order = [items[r.attrib["idref"]] for r in opf.findall(".//o:spine/o:itemref", o)
                 if r.attrib.get("idref") in items]
        out = []
        for href in order:
            try:
                out.append(html_to_text(z.read(base + href).decode("utf-8", "replace")))
            except KeyError:
                continue
        return "\n\n".join(out)


def pdf_to_text(path: Path) -> str:
    """Pages are separated by form feeds so passages can show page numbers."""
    try:
        from pypdf import PdfReader
        reader = PdfReader(str(path))
        return "\f".join((pg.extract_text() or "") for pg in reader.pages) + "\f"
    except ImportError:
        pass
    if shutil.which("pdftotext"):
        r = subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True,
                           text=True, check=True)
        return r.stdout
    raise RuntimeError("To import PDFs, install pypdf (sudo dnf install python3-pypdf) "
                       "or poppler-utils.")


def extract(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in (".txt", ".md", ".text"):
        return path.read_text(encoding="utf-8", errors="replace")
    if ext in (".html", ".htm", ".xhtml"):
        return html_to_text(path.read_text(encoding="utf-8", errors="replace"))
    if ext == ".epub":
        return epub_to_text(path)
    if ext == ".pdf":
        return pdf_to_text(path)
    raise ValueError(f"Can't read {ext} files (use PDF, EPUB, HTML or text)")


# --------------------------------------------------------------- passages
@dataclass
class Passage:
    book: str       # book id
    index: int
    page: int       # 0 if unknown
    text: str


def split_passages(text: str) -> list[tuple[int, str]]:
    """Split into (page, paragraph) pairs; long runs without blank lines are
    chunked so search results stay readable."""
    out = []
    for page_no, page in enumerate(text.split("\f"), start=1):
        paras = re.split(r"\n\s*\n", page)
        if len(paras) <= 2 and page.count("\n") > 20:
            lines = page.splitlines()
            paras = ["\n".join(lines[i:i + 8]) for i in range(0, len(lines), 8)]
        for para in paras:
            t = re.sub(r"[ \t]+", " ", para).strip()
            t = re.sub(r"-\n(\w)", r"\1", t)          # re-join hyphenated words
            t = re.sub(r"\s*\n\s*", " ", t)
            if len(t) >= 3:
                out.append((page_no if "\f" in text else 0, t))
    return out


# ------------------------------------------------------------- Liber AL
_AL_MARK = ("had! the manifestation of nuit",)
_HEADING = re.compile(r"^\s*(?:(?i:chapter)\b.*|(?i:cap)\.?\s.*|[IVXLC]+\.?|[A-Z][A-Z .]+)\s*$")


def looks_like_liber_al(text: str) -> bool:
    head = text[:6000].lower()
    return any(m in head for m in _AL_MARK)


def parse_liber_al(text: str) -> dict[tuple[int, int], str]:
    """Find numbered verses; a chapter starts each time numbering restarts at 1."""
    verses: dict[tuple[int, int], str] = {}
    chapter, last = 0, 0
    # "1. Had! …", or numbered with the chapter as in "I,1: Had! …" / "10: Let …"
    num = r"(?:(?:III|II|I)\s*[,.]\s*)?(\d{1,2})\s*[.:]"
    pattern = re.compile(rf"(?m)^\s*{num}\s*(.+?)(?=^\s*{num}|\Z)", re.S)
    for m in pattern.finditer(text):
        n = int(m.group(1))
        if n == 1 and (chapter == 0 or last >= 20):
            chapter += 1
        elif n != last + 1:
            continue
        if chapter == 0 or chapter > 3:
            continue
        lines = m.group(2).rstrip().splitlines()
        while len(lines) > 1 and (not lines[-1].strip() or _HEADING.match(lines[-1])):
            lines.pop()   # drop a chapter heading caught after the last verse
        body = re.sub(r"\s+", " ", " ".join(lines)).strip()
        verses[(chapter, n)] = body
        last = n
    return verses


ROMAN = {1: "I", 2: "II", 3: "III"}
_REF = re.compile(r"(?i)\b(?:AL\s*)?(III|II|I|[123])\s*[:.,]\s*(\d{1,2})\b")


def parse_ref(s: str) -> tuple[int, int] | None:
    m = _REF.search(s.strip())
    if not m:
        return None
    ch = {"I": 1, "II": 2, "III": 3}.get(m.group(1).upper()) or int(m.group(1))
    return ch, int(m.group(2))


def ref_patterns(ch: int, v: int) -> re.Pattern:
    r = ROMAN[ch]
    return re.compile(rf"(?<![A-Za-z0-9]){r}\s*[.:,]\s*{v}(?!\d)|(?<!\d){ch}\s*:\s*{v}(?!\d)")


# ---------------------------------------------------------------- library
@dataclass
class Book:
    id: str
    title: str
    source: str
    kind: str = ""       # "liber-al" or ""

    @property
    def text_path(self) -> Path:
        return library_dir() / f"{self.id}.txt"


class Library:
    def __init__(self):
        self.books: list[Book] = []
        self._passages: dict[str, list[Passage]] = {}
        self._al: dict[tuple[int, int], str] | None = None
        self.load()

    @property
    def index_path(self) -> Path:
        return library_dir() / "books.json"

    def load(self):
        try:
            data = json.loads(self.index_path.read_text())
            self.books = [Book(**b) for b in data]
        except (FileNotFoundError, json.JSONDecodeError):
            self.books = []
        self.books = [b for b in self.books if b.text_path.exists()]
        self._passages.clear()
        self._al = None

    def save(self):
        self.index_path.write_text(json.dumps([b.__dict__ for b in self.books], indent=1))

    def add(self, path: str | Path, title: str = "") -> Book:
        path = Path(path)
        text = extract(path)
        if len(text.strip()) < 50:
            raise ValueError("No text found in that file (is it a scanned PDF without text?)")
        base = re.sub(r"[^a-z0-9]+", "-", (title or path.stem).lower()).strip("-")[:40] or "book"
        bid, n = base, 2
        while any(b.id == bid for b in self.books):
            bid, n = f"{base}-{n}", n + 1
        kind = "liber-al" if looks_like_liber_al(text) else ""
        book = Book(bid, title or path.stem, path.name, kind)
        book.text_path.write_text(text)
        self.books.append(book)
        self.save()
        self._al = None
        return book

    def remove(self, book_id: str):
        for b in list(self.books):
            if b.id == book_id:
                b.text_path.unlink(missing_ok=True)
                self.books.remove(b)
        self._passages.pop(book_id, None)
        self._al = None
        self.save()

    def rename(self, book_id: str, title: str):
        for b in self.books:
            if b.id == book_id:
                b.title = title
        self.save()

    def set_liber_al(self, book_id: str, on: bool):
        for b in self.books:
            if b.id == book_id:
                b.kind = "liber-al" if on else ""
        self._al = None
        self.save()

    def book(self, book_id: str) -> Book | None:
        return next((b for b in self.books if b.id == book_id), None)

    def passages(self, book: Book) -> list[Passage]:
        if book.id not in self._passages:
            text = book.text_path.read_text()
            self._passages[book.id] = [Passage(book.id, i, pg, t)
                                       for i, (pg, t) in enumerate(split_passages(text))]
        return self._passages[book.id]

    # -------------------------------------------------------------- search
    def search(self, terms: list[str], limit: int = 30, book_ids=None) -> list[tuple[float, Passage]]:
        """Rank passages by how many of the terms they contain (whole words,
        case-insensitive); passages matching more distinct terms come first."""
        pats = [(t, re.compile(rf"(?i)(?<!\w){re.escape(t)}(?!\w)")) for t in terms if t.strip()]
        hits = []
        for b in self.books:
            if book_ids and b.id not in book_ids:
                continue
            for p in self.passages(b):
                distinct, total = 0, 0
                for t, pat in pats:
                    k = len(pat.findall(p.text))
                    if k:
                        distinct += 1
                        total += k
                if distinct:
                    score = distinct * 10 + min(total, 10) - len(p.text) / 4000
                    hits.append((score, p))
        hits.sort(key=lambda h: -h[0])
        return hits[:limit]

    def liber_al(self) -> dict[tuple[int, int], str]:
        if self._al is None:
            self._al = {}
            for b in self.books:
                if b.kind == "liber-al":
                    self._al = parse_liber_al(b.text_path.read_text())
                    if self._al:
                        break
        return self._al

    def verse(self, ch: int, v: int) -> str | None:
        return self.liber_al().get((ch, v))

    def commentary(self, ch: int, v: int, limit: int = 20) -> list[Passage]:
        """Passages in your other books that cite this verse (I.57, I:57, 1:57…)."""
        pat = ref_patterns(ch, v)
        out = []
        for b in self.books:
            if b.kind == "liber-al":
                continue
            for p in self.passages(b):
                if pat.search(p.text):
                    out.append(p)
                    if len(out) >= limit:
                        return out
        return out


def snippet(text: str, terms: list[str], width: int = 320) -> str:
    """A window of the passage around the first matching term."""
    low = text.lower()
    pos = min((low.find(t.lower()) for t in terms if t and low.find(t.lower()) >= 0), default=0)
    start = max(0, pos - width // 3)
    s = text[start:start + width]
    return ("…" if start else "") + s + ("…" if start + width < len(text) else "")
