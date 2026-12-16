"""Match a folder of card pictures to the 78 cards.

Tahuti ships only its own symbolic faces. If you own a scan or photos of a
deck, point the app at the folder and these pictures are shown instead. The
pictures stay where they are; only the folder path and the matches are saved
(~/.local/share/tahuti/deck.json).

Names are matched loosely, so most deck folders work as they are:
"00 Fool.jpg", "Atu-XI-Lust.png", "Cups-03.jpg", "Three of Cups.png",
"Disks---Queen-of-Disks.jpg", "Coins 10.jpg", "card-back.jpg".
This module has no Qt dependency, so the web edition can use it too.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

IMAGE_EXT = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"}

SUIT_WORDS = {"wands": "wands", "wand": "wands", "rods": "wands", "batons": "wands",
              "cups": "cups", "cup": "cups", "chalices": "cups",
              "swords": "swords", "sword": "swords",
              "disks": "disks", "disk": "disks", "discs": "disks", "disc": "disks",
              "pentacles": "disks", "pentacle": "disks", "coins": "disks", "coin": "disks"}
RANKS = ("princess", "prince", "queen", "knight")
NUMBER_WORDS = {"ace": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
                "seven": 7, "eight": 8, "nine": 9, "ten": 10}
# Thoth titles first, then other common names for the same trump.
MAJOR_WORDS = [
    (0, ["fool"]), (1, ["magus", "magician", "juggler"]), (2, ["priestess"]),
    (3, ["empress"]), (4, ["emperor"]), (5, ["hierophant", "pope"]), (6, ["lovers"]),
    (7, ["chariot"]), (8, ["adjustment", "justice"]), (9, ["hermit"]),
    (10, ["fortune", "wheel"]), (11, ["lust", "strength"]), (12, ["hanged"]),
    (13, ["death"]), (14, ["art", "temperance"]), (15, ["devil"]), (16, ["tower"]),
    (17, ["star"]), (18, ["moon"]), (19, ["sun"]), (20, ["aeon", "judgement", "judgment"]),
    (21, ["universe", "world"]),
]
ROMAN = {r: i for i, r in enumerate(
    ["0", "i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x", "xi", "xii", "xiii",
     "xiv", "xv", "xvi", "xvii", "xviii", "xix", "xx", "xxi"])}


def _tokens(name: str) -> list[str]:
    stem = name.rsplit(".", 1)[0].lower()
    return re.findall(r"[a-z]+|\d+", stem)


def card_id_for(filename: str) -> str | None:
    """Return a card id such as "atu-11", "cups-3" or "disks-queen", "back", or None."""
    t = _tokens(filename)
    words = set(t)
    if words & {"back", "reverse", "backs"}:
        return "back"
    if words & {"box", "cover", "catalog", "catalogue", "booklet", "3d"}:
        return None
    suits = [SUIT_WORDS[w] for w in t if w in SUIT_WORDS]
    if suits:
        suit = suits[-1]
        for rank in RANKS:
            if rank in words:
                return f"{suit}-{rank}"
        if "king" in words:          # some Thoth scans label the Knight "King"
            return f"{suit}-knight"
        for w in t:
            if w in NUMBER_WORDS:
                return f"{suit}-{NUMBER_WORDS[w]}"
        nums = [int(w) for w in t if w.isdigit() and 1 <= int(w) <= 10]
        if nums:
            return f"{suit}-{nums[-1]}"
        return None
    for n, names in MAJOR_WORDS:
        if words & set(names):
            return f"atu-{n}"
    if "atu" in words or "trump" in words:
        romans = [ROMAN[w] for w in t if w in ROMAN and w != "0"]
        if romans:
            return f"atu-{romans[0]}"
    nums = [int(w) for w in t if w.isdigit()]
    if nums and nums[0] <= 21:
        return f"atu-{nums[0]}"
    return None


def match_folder(folder: str | Path) -> dict[str, str]:
    """Map card ids (and "back") to file names inside the folder."""
    folder = Path(folder)
    out: dict[str, str] = {}
    for p in sorted(folder.iterdir(), key=lambda p: p.name.lower()):
        if p.suffix.lower() not in IMAGE_EXT or not p.is_file():
            continue
        cid = card_id_for(p.name)
        if cid and cid not in out:
            out[cid] = p.name
    return out


def settings_path() -> Path:
    base = Path(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"))
    p = base / "tahuti"
    p.mkdir(parents=True, exist_ok=True)
    return p / "deck.json"


def load() -> dict:
    try:
        d = json.loads(settings_path().read_text())
        if Path(d.get("folder", "")).is_dir():
            return d
    except (OSError, ValueError):
        pass
    return {}


def save(folder: str | Path | None) -> dict:
    if not folder:
        try:
            settings_path().unlink()
        except OSError:
            pass
        return {}
    d = {"folder": str(Path(folder).resolve()), "files": match_folder(folder)}
    settings_path().write_text(json.dumps(d, indent=1))
    return d
