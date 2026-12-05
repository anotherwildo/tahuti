"""Saved readings."""
from __future__ import annotations

import json
import os
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path


def journal_path() -> Path:
    base = Path(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"))
    p = base / "tahuti"
    p.mkdir(parents=True, exist_ok=True)
    return p / "journal.json"


@dataclass
class Reading:
    time: str                 # ISO local time
    thelemic: str
    question: str
    spread: str               # spread key
    cards: list               # card ids, in position order
    notes: str = ""
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:10])


class Journal:
    def __init__(self):
        self.readings: list[Reading] = []
        try:
            self.readings = [Reading(**r) for r in json.loads(journal_path().read_text())]
        except (FileNotFoundError, json.JSONDecodeError, TypeError):
            self.readings = []

    def save(self):
        tmp = journal_path().with_suffix(".tmp")
        tmp.write_text(json.dumps([asdict(r) for r in self.readings], indent=1,
                                  ensure_ascii=False))
        tmp.replace(journal_path())

    def add(self, r: Reading):
        self.readings.insert(0, r)
        self.save()

    def delete(self, rid: str):
        self.readings = [r for r in self.readings if r.id != rid]
        self.save()
