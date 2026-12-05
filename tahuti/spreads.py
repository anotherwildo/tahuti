"""Spreads: positions and where they sit on the table (in card widths/heights)."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Spread:
    key: str
    name: str
    about: str
    positions: list          # (label, meaning, x, y) – x, y in card units
    dignities: bool = False  # show elemental dignities (row spreads)


SPREADS = [
    Spread("one", "One card", "A single card for the day or for a simple question.",
           [("The card", "The answer, or the force at work today.", 0, 0)]),
    Spread("three", "Three cards", "Read as one sentence. The middle card is the heart of the "
           "matter and is modified by its neighbours (elemental dignities).",
           [("Before", "What leads into the matter.", 0, 0),
            ("The matter", "The heart of it now.", 1.15, 0),
            ("After", "Where it is going.", 2.3, 0)], dignities=True),
    Spread("five", "Five cards in a row", "A longer sentence, read left to right; each card "
           "is modified by the cards beside it.",
           [("Root", "Where it comes from.", 0, 0),
            ("Approach", "How it is developing.", 1.15, 0),
            ("The matter", "The heart of it.", 2.3, 0),
            ("Turning", "What changes it.", 3.45, 0),
            ("Outcome", "Where it leads.", 4.6, 0)], dignities=True),
    Spread("tree", "Tree of Life", "Ten cards on the ten Sephiroth, from the highest aim "
           "down to the outcome in the world.",
           [("1 Kether", "The highest aim; the essence of the question.", 1.2, 0),
            ("2 Chokmah", "The driving will behind it.", 2.4, 0.55),
            ("3 Binah", "Understanding; what gives it form and limits.", 0, 0.55),
            ("4 Chesed", "What expands, protects and blesses.", 2.4, 1.75),
            ("5 Geburah", "What must be cut away or faced.", 0, 1.75),
            ("6 Tiphareth", "The heart of the matter; the self.", 1.2, 2.3),
            ("7 Netzach", "Desires and feelings.", 2.4, 3.45),
            ("8 Hod", "Thoughts, plans and communication.", 0, 3.45),
            ("9 Yesod", "The foundation; dreams and the unconscious.", 1.2, 4.0),
            ("10 Malkuth", "The outcome in the world.", 1.2, 5.2)]),
    Spread("celtic", "Celtic Cross", "The familiar ten-card spread.",
           [("1 Present", "The situation now.", 1.2, 1.3),
            ("2 Crossing", "What helps or hinders.", 1.45, 1.55),
            ("3 Foundation", "What lies beneath.", 1.2, 2.6),
            ("4 Past", "What is passing away.", 0, 1.3),
            ("5 Crown", "What could be; the best possible.", 1.2, 0),
            ("6 Near future", "What is coming next.", 2.4, 1.3),
            ("7 Yourself", "Your attitude.", 3.8, 3.15),
            ("8 Surroundings", "Others and the environment.", 3.8, 2.1),
            ("9 Hopes & fears", "What you hope for or dread.", 3.8, 1.05),
            ("10 Outcome", "Where it is heading.", 3.8, 0)]),
]
BY_KEY = {s.key: s for s in SPREADS}
