import io
import zipfile
from datetime import datetime, timezone

import pytest

from tahuti import library as lib
from tahuti.cards import BY_ID, DECK, PATHS, dignity
from tahuti.spreads import SPREADS
from tahuti.thelemic import thelemic_date


def test_deck_complete_and_thoth_attributions():
    assert len(DECK) == 78 and len({c.id for c in DECK}) == 78
    majors = [c for c in DECK if c.arcana == "major"]
    assert len(majors) == 22 and sorted(c.path for c in majors) == list(range(11, 33))
    assert BY_ID["atu-4"].hebrew_name == "Tzaddi" and BY_ID["atu-4"].path == 28
    assert BY_ID["atu-17"].hebrew_name == "He" and BY_ID["atu-17"].path == 15
    assert BY_ID["atu-8"].name == "Adjustment" and BY_ID["atu-11"].name == "Lust"
    assert BY_ID["swords-3"].title == "Sorrow" and BY_ID["swords-3"].attribution == "Saturn in Libra"
    assert BY_ID["disks-10"].sephira == 10
    for c in DECK:
        assert c.meaning and c.keywords and c.element in ("Fire", "Water", "Air", "Earth")
    assert set(PATHS) == set(range(11, 33))


def test_decans_cover_each_sign_three_times():
    signs = {}
    for c in DECK:
        if " in " in c.attribution:
            s = c.attribution.split(" in ")[1]
            signs[s] = signs.get(s, 0) + 1
    assert len(signs) == 12 and set(signs.values()) == {3}


def test_dignities():
    w, c, s, d = BY_ID["wands-2"], BY_ID["cups-2"], BY_ID["swords-2"], BY_ID["disks-2"]
    assert dignity(w, c, c)[0] == "ill-dignified"      # fire between waters
    assert dignity(w, s, s)[0] == "well-dignified"     # fire between airs
    assert dignity(s, w, d)[0] == "mixed"              # air: friendly fire, contrary earth
    assert dignity(w, None, None)[0] == "neutral"


def test_spreads_well_formed():
    for sp in SPREADS:
        assert sp.positions and all(len(p) == 4 for p in sp.positions)


def test_thelemic_date_matches_site_rule():
    short, long = thelemic_date(datetime(2026, 12, 4, 23, 0, tzinfo=timezone.utc))
    assert "Anno Vxii" in short and "♐" in short and "Sagittarius" in long
    assert "Anno Vxi" in thelemic_date(datetime(2026, 3, 1, tzinfo=timezone.utc))[0]
    assert thelemic_date(datetime(1904, 4, 8, 12, tzinfo=timezone.utc))[0].endswith("Anno 0")


def test_thelemic_date_calculator_rules():
    from zoneinfo import ZoneInfo
    # Before the equinox of 1904 there is no Anno.
    short, long = thelemic_date(datetime(1875, 10, 12, 23, 30, tzinfo=ZoneInfo("Europe/London")))
    assert "Anno" not in short and "Anno" not in long and "Dies Martis" in short
    # The day of the week follows the chosen zone: Friday evening in New York is Saturday in Tokyo.
    t = datetime(2026, 12, 19, 0, 30, tzinfo=timezone.utc)
    assert "Dies Veneris" in thelemic_date(t.astimezone(ZoneInfo("America/New_York")))[0]
    assert "Dies Saturni" in thelemic_date(t.astimezone(ZoneInfo("Asia/Tokyo")))[0]
    # Each 22nd year begins a new cycle with year 0.
    assert thelemic_date(datetime(2014, 6, 1, tzinfo=timezone.utc))[0].endswith("Anno V0")
    assert thelemic_date(datetime(1909, 6, 1, tzinfo=timezone.utc))[0].endswith("Anno 0v")


@pytest.fixture
def library(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    return lib.Library()


def _al_like(tmp_path):
    # A stand-in with the same shape as Liber AL (not its text).
    lines = ["THE BOOK", "", "1. Had! The manifestation of Nuit.", ""]
    lines += [f"{n}. Verse {n} of the first chapter." for n in range(2, 67)]
    lines += ["", "CHAPTER II", ""] + [f"{n}. Verse {n} of the second." for n in range(1, 80)]
    lines += ["", "CHAPTER III", ""] + [f"{n}. Verse {n} of the third." for n in range(1, 76)]
    p = tmp_path / "al.txt"
    p.write_text("\n".join(lines), encoding="utf-8")
    return p


def test_liber_al_detection_and_verses(library, tmp_path):
    b = library.add(_al_like(tmp_path), "Liber AL")
    assert b.kind == "liber-al"
    assert library.verse(1, 57) == "Verse 57 of the first chapter."
    assert library.verse(2, 79) == "Verse 79 of the second."
    assert library.verse(3, 75) == "Verse 75 of the third."


def test_commentary_and_search(library, tmp_path):
    library.add(_al_like(tmp_path), "Liber AL")
    com = tmp_path / "comment.txt"
    com.write_text("Notes.\n\nOn I. 57 the commentator writes about the letters.\n\n"
                   "Unrelated: I. 5 and 1:570 should not match.\n\n"
                   "The Lord of Strife is Saturn in Leo.")
    library.add(com, "Commentary")
    hits = library.commentary(1, 57)
    assert len(hits) == 1 and "commentator" in hits[0].text
    res = library.search(BY_ID["wands-5"].search)
    assert res and "Strife" in res[0][1].text
    assert lib.parse_ref("AL III:22") == (3, 22) and lib.parse_ref("2.9") == (2, 9)


def test_epub_and_html_import(library, tmp_path):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("META-INF/container.xml",
                   '<container xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
                   '<rootfiles><rootfile full-path="OEBPS/c.opf"/></rootfiles></container>')
        z.writestr("OEBPS/c.opf",
                   '<package xmlns="http://www.idpf.org/2007/opf"><manifest>'
                   '<item id="a" href="a.xhtml"/><item id="b" href="b.xhtml"/></manifest>'
                   '<spine><itemref idref="a"/><itemref idref="b"/></spine></package>')
        z.writestr("OEBPS/a.xhtml", "<html><body><h1>Atu XI</h1><p>Lust is the card of "
                   "the Beast and the Woman, written in my own words here.</p></body></html>")
        z.writestr("OEBPS/b.xhtml", "<html><body><p>Second chapter about Adjustment and "
                   "balance, also just test text.</p></body></html>")
    f = tmp_path / "book.epub"
    f.write_bytes(buf.getvalue())
    library.add(f, "Test book")
    assert library.search(["Lust"])[0][1].text.startswith("Lust is the card")
    assert library.search(["Adjustment"])


def test_pdf_import(library, tmp_path):
    pypdf = pytest.importorskip("pypdf")
    from pypdf import PdfWriter
    from pypdf.generic import (DecodedStreamObject, DictionaryObject, NameObject)
    w = PdfWriter()
    page = w.add_blank_page(300, 300)
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                             NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject(
        {NameObject("/F1"): w._add_object(font)})})
    s = DecodedStreamObject()
    s.set_data(b"BT /F1 12 Tf 20 200 Td (The Hermit carries the lamp alone through the dark night of the soul, in test text.) Tj ET")
    page[NameObject("/Contents")] = w._add_object(s)
    f = tmp_path / "t.pdf"
    with open(f, "wb") as fh:
        w.write(fh)
    assert pypdf
    library.add(f, "PDF book")
    hit = library.search(["Hermit"])[0][1]
    assert "lamp" in hit.text and hit.page == 1


def test_deck_image_names_match_cards(tmp_path, monkeypatch):
    from tahuti import deckimages
    names = ["00---Fool.jpg", "08---Adjustment.jpg", "11 Lust.png", "18---Moon2.jpg",
             "Atu-XIV-Art.png", "Cups-03.jpg", "Three of Swords.png", "Coins 10.jpg",
             "Disks---Princess-of-Disks.jpg", "Wands---Prince-of-Wands.jpg",
             "_Card-back.jpg", "_Box-Cover.jpg", "Catalog.pdf"]
    for n in names:
        (tmp_path / n).write_bytes(b"x")
    got = deckimages.match_folder(tmp_path)
    assert got == {"atu-0": "00---Fool.jpg", "atu-8": "08---Adjustment.jpg",
                   "atu-11": "11 Lust.png", "atu-18": "18---Moon2.jpg",
                   "atu-14": "Atu-XIV-Art.png", "cups-3": "Cups-03.jpg",
                   "swords-3": "Three of Swords.png", "disks-10": "Coins 10.jpg",
                   "disks-princess": "Disks---Princess-of-Disks.jpg",
                   "wands-prince": "Wands---Prince-of-Wands.jpg", "back": "_Card-back.jpg"}
    assert set(got) - {"back"} <= set(BY_ID)
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    saved = deckimages.save(tmp_path)
    assert deckimages.load() == saved and saved["files"]["cups-3"] == "Cups-03.jpg"
    deckimages.save(None)
    assert deckimages.load() == {}


def test_liber_al_with_chapter_numbered_verses():
    text = ("Chapter I\nI,1: Had! The manifestation of Nuit.\nI,2: The unveiling of the company "
            "of heaven.\nI,3: Every man and every woman is a star.\n10: Let my servants be few.\n")
    v = lib.parse_liber_al(text)
    assert v[(1, 1)] == "Had! The manifestation of Nuit." and v[(1, 3)].endswith("a star.")
