"""The 78 cards of the Thoth deck: titles, correspondences and short
meanings written for this app (not quoted from any book).

Attributions follow The Book of Thoth: Atu IV The Emperor takes Tzaddi and
Atu XVII The Star takes He (Liber AL I:57); Adjustment is VIII and Lust is XI.
Colours are the King scale of the Golden Dawn / Liber 777.
"""
from __future__ import annotations

from dataclasses import dataclass, field

SEPHIROTH = ["Kether", "Chokmah", "Binah", "Chesed", "Geburah",
             "Tiphareth", "Netzach", "Hod", "Yesod", "Malkuth"]

# path number -> (from sephira, to sephira), 1-based Sephiroth
PATHS = {
    11: (1, 2), 12: (1, 3), 13: (1, 6), 14: (2, 3), 15: (2, 6), 16: (2, 4),
    17: (3, 6), 18: (3, 5), 19: (4, 5), 20: (4, 6), 21: (4, 7), 22: (5, 6),
    23: (5, 8), 24: (6, 7), 25: (6, 9), 26: (6, 8), 27: (7, 8), 28: (7, 9),
    29: (7, 10), 30: (8, 9), 31: (8, 10), 32: (9, 10),
}

GLYPH = {
    "Aries": "♈", "Taurus": "♉", "Gemini": "♊", "Cancer": "♋", "Leo": "♌", "Virgo": "♍",
    "Libra": "♎", "Scorpio": "♏", "Sagittarius": "♐", "Capricorn": "♑",
    "Aquarius": "♒", "Pisces": "♓",
    "Sun": "☉", "Moon": "☽", "Mercury": "☿", "Venus": "♀", "Mars": "♂",
    "Jupiter": "♃", "Saturn": "♄",
    # elements are drawn as triangles on the card faces (few fonts have the glyphs)
    "Fire": "", "Water": "", "Air": "", "Earth": "",
}

TEXT_STYLE = "\ufe0e"  # variation selector: plain-text glyph, not a coloured emoji

KING_COLOURS = {
    "Air": "#f5ec9a", "Water": "#1f4fa8", "Fire": "#e8431c", "Earth": "#c9b26b",
    "Mercury": "#f2d21b", "Moon": "#2d6fd1", "Venus": "#1f9a57", "Sun": "#f08a1c",
    "Mars": "#d42020", "Jupiter": "#7a3fb0", "Saturn": "#3a2f8f",
    "Aries": "#d42020", "Taurus": "#e0561e", "Gemini": "#f08a1c", "Cancer": "#e7a51b",
    "Leo": "#e6d31c", "Virgo": "#9ccc2c", "Libra": "#1f9a57", "Scorpio": "#1c8f86",
    "Sagittarius": "#2d6fd1", "Capricorn": "#3a2f8f", "Aquarius": "#7a3fb0",
    "Pisces": "#a41f4f",
}
SUIT_ELEMENT = {"Wands": "Fire", "Cups": "Water", "Swords": "Air", "Disks": "Earth"}
COURT_ELEMENT = {"Knight": "Fire", "Queen": "Water", "Prince": "Air", "Princess": "Earth"}
COURT_SEPHIRA = {"Knight": 2, "Queen": 3, "Prince": 6, "Princess": 10}


@dataclass
class Card:
    id: str                 # e.g. "atu-11", "wands-5", "cups-queen"
    name: str               # "Lust", "Five of Wands", "Queen of Cups"
    arcana: str             # "major" or "minor"
    number: str             # "XI", "5", "Queen"
    suit: str = ""          # Wands / Cups / Swords / Disks
    title: str = ""         # Thoth title, e.g. "Strife", "The Lord of Strife"
    hebrew: str = ""        # letter for the Atu
    hebrew_name: str = ""
    path: int = 0
    attribution: str = ""   # planet / sign / element, or "Saturn in Leo"
    element: str = ""       # Fire / Water / Air / Earth (for dignities)
    sephira: int = 0        # 1-10 for small cards and courts
    keywords: list = field(default_factory=list)
    meaning: str = ""
    note: str = ""          # extra Thoth-specific note
    search: list = field(default_factory=list)  # terms for finding passages in your books

    @property
    def colour(self) -> str:
        key = self.attribution.split(" in ")[-1] if self.attribution else self.element
        return KING_COLOURS.get(key, KING_COLOURS.get(self.element, "#888888"))

    @property
    def glyph(self) -> str:
        """Planet/sign glyphs, asking for text (not emoji) presentation."""
        t = TEXT_STYLE
        if " in " in self.attribution:
            a, b = self.attribution.split(" in ")
            return f"{GLYPH.get(a, '')}{t} {GLYPH.get(b, '')}{t}"
        g = GLYPH.get(self.attribution, GLYPH.get(self.element, ""))
        return g + t if g else ""


# ------------------------------------------------------------------ Atu
_MAJORS = [
    # number, name, old title, hebrew, letter name, path, attribution, element, keywords, meaning, extra search terms
    ("0", "The Fool", "", "א", "Aleph", 11, "Air", "Air",
     ["beginning", "innocence", "the leap", "pure potential"],
     "The breath before anything is formed: openness, spontaneity and the courage to step "
     "into the unknown. In a practical question it calls for trust and freshness, though "
     "it can warn of folly where judgment is needed.",
     ["Fool", "Green Man", "Dionysus", "Zero", "Harpocrates"]),
    ("I", "The Magus", "The Juggler", "ב", "Beth", 12, "Mercury", "Air",
     ["skill", "will", "communication", "craft"],
     "The Word that sets things in motion: intelligence, adaptability and the ability to "
     "turn ideas into action. Speak and act with focus; beware of trickery, in others or "
     "in yourself.",
     ["Magus", "Magician", "Mercury", "Thoth", "Logos", "Word"]),
    ("II", "The Priestess", "The High Priestess", "ג", "Gimel", 13, "Moon", "Water",
     ["intuition", "purity", "hidden knowledge", "receptivity"],
     "The silent veil of light between the highest and the human heart. Wait, listen and "
     "trust what you sense before you can prove it; change is coming, but it is not yet "
     "the time to force it.",
     ["Priestess", "Isis", "Artemis", "veil"]),
    ("III", "The Empress", "", "ד", "Daleth", 14, "Venus", "Earth",
     ["love", "fertility", "beauty", "abundance"],
     "The door through which life comes into form: love, pleasure, growth and the "
     "nourishing side of nature. Things ripen when tended; enjoy them without clinging.",
     ["Empress", "Venus", "door"]),
    ("IV", "The Emperor", "", "צ", "Tzaddi", 28, "Aries", "Fire",
     ["authority", "energy", "ambition", "order"],
     "Fiery rulership: drive, leadership and the power to establish and defend. Take "
     "charge and build structure, but rule with vision rather than mere force.",
     ["Emperor", "Tzaddi", "Aries", "Sulphur"]),
    ("V", "The Hierophant", "", "ו", "Vau", 16, "Taurus", "Earth",
     ["teaching", "initiation", "endurance", "revelation"],
     "The teacher who joins the eternal to the earthly. Seek instruction, initiation or a "
     "deeper explanation; patience and steady work reveal what is hidden.",
     ["Hierophant", "Vau", "Taurus", "initiation"]),
    ("VI", "The Lovers", "", "ז", "Zain", 17, "Gemini", "Air",
     ["union of opposites", "choice", "inspiration", "analysis"],
     "The marriage of opposites through which something new is born. A choice or a union "
     "is at hand; bring both sides of the matter together rather than cutting one away.",
     ["Lovers", "Brothers", "Royal Marriage", "Chymical", "Zain", "Gemini"]),
    ("VII", "The Chariot", "", "ח", "Cheth", 18, "Cancer", "Water",
     ["triumph", "protection", "devotion", "the Grail carried onward"],
     "The charioteer who bears the Holy Grail and needs no reins. Victory through holding "
     "steady to your purpose; success may come from staying still and letting the work "
     "carry you.",
     ["Chariot", "Cheth", "Cancer", "Grail"]),
    ("VIII", "Adjustment", "Justice", "ל", "Lamed", 22, "Libra", "Air",
     ["balance", "karma", "precision", "settlement"],
     "Not judgment from outside but nature's own correction of every imbalance. Matters "
     "settle exactly as they must; act fairly, weigh carefully and accept the result.",
     ["Adjustment", "Justice", "Lamed", "Libra", "Ma'at", "Maat", "balance"]),
    ("IX", "The Hermit", "", "י", "Yod", 20, "Virgo", "Earth",
     ["solitude", "wisdom", "inner light", "illumination from within"],
     "The secret seed of light carried alone through the dark. Withdraw, reflect and "
     "follow your own lamp; guidance comes from within rather than from the crowd.",
     ["Hermit", "Yod", "Virgo", "lamp"]),
    ("X", "Fortune", "The Wheel of Fortune", "כ", "Kaph", 21, "Jupiter", "Fire",
     ["change of fortune", "cycles", "opportunity", "the turning wheel"],
     "The ever-turning wheel of change. Luck shifts, often suddenly; seize the moment that "
     "comes, and do not cling to the position you hold now.",
     ["Fortune", "Wheel", "Kaph", "Jupiter", "Sphinx"]),
    ("XI", "Lust", "Strength", "ט", "Teth", 19, "Leo", "Fire",
     ["courage", "vitality", "ecstasy", "passion mastered by joy"],
     "Strength that comes not from restraint but from delight: the Woman who rides and "
     "rejoices in the Beast. Act with courage and passion; let enthusiasm be your power.",
     ["Lust", "Strength", "Teth", "Leo", "Babalon", "Beast", "Scarlet Woman"]),
    ("XII", "The Hanged Man", "", "מ", "Mem", 23, "Water", "Water",
     ["surrender", "sacrifice", "suspension", "reversal of view"],
     "Redemption through letting go, the old way of sacrifice. A pause, a loss or a "
     "surrender that turns things upside down; consider whether the sacrifice is truly "
     "needed.",
     ["Hanged Man", "Mem", "sacrifice", "drowned"]),
    ("XIII", "Death", "", "נ", "Nun", 24, "Scorpio", "Water",
     ["transformation", "endings", "renewal", "release"],
     "The dance of change in which every ending is a new seed. Something is finished and "
     "transforming; release it so that the new form can grow.",
     ["Death", "Nun", "Scorpio", "putrefaction"]),
    ("XIV", "Art", "Temperance", "ס", "Samekh", 25, "Sagittarius", "Fire",
     ["synthesis", "alchemy", "balance through combination", "aspiration"],
     "The alchemical marriage that fuses fire and water into a new substance. Combine, "
     "blend and refine; the right mix of opposites produces success.",
     ["Art", "Temperance", "Samekh", "Sagittarius", "alchemy", "V.I.T.R.I.O.L."]),
    ("XV", "The Devil", "", "ע", "Ayin", 26, "Capricorn", "Earth",
     ["creative energy", "ambition", "materiality", "the joy of the world"],
     "Pan: the creative, laughing force in all matter. Ambition, earthiness and raw "
     "energy; enjoy them freely, but be aware of where you may be bound.",
     ["Devil", "Ayin", "Capricorn", "Pan", "Baphomet"]),
    ("XVI", "The Tower", "War", "פ", "Peh", 27, "Mars", "Fire",
     ["upheaval", "sudden change", "destruction of the false", "awakening"],
     "Lightning that destroys what is false so that something truer can stand. Sudden "
     "change, conflict or revelation; let go of what cannot survive the shock.",
     ["Tower", "Peh", "Mars", "Eye of Horus", "War"]),
    ("XVII", "The Star", "", "ה", "He", 15, "Aquarius", "Air",
     ["hope", "inspiration", "openness", "the waters of life"],
     "Nuit's starlight pouring the waters of life: hope, renewal and a clear view of the "
     "highest aim. Trust the future and stay open to inspiration.",
     ["Star", "Nuit", "Aquarius", "He"]),
    ("XVIII", "The Moon", "", "ק", "Qoph", 29, "Pisces", "Water",
     ["illusion", "the threshold", "dreams", "the dark before dawn"],
     "The haunted gateway of night through which the Sun is reborn. Fears, illusions and "
     "uncertainty; move carefully, trust deeper instinct and wait for the light.",
     ["Moon", "Qoph", "Pisces", "Khephra", "Anubis", "twilight"]),
    ("XIX", "The Sun", "", "ר", "Resh", 30, "Sun", "Fire",
     ["glory", "joy", "clarity", "freedom"],
     "The Lord of the New Aeon: light, health, success and shared joy. Things go well and "
     "come into the open; be generous and enjoy it.",
     ["Sun", "Resh", "Heru", "children"]),
    ("XX", "The Aeon", "Judgement", "ש", "Shin", 31, "Fire", "Fire",
     ["a new age", "awakening", "decision", "renewal of the whole"],
     "The coming of the Aeon of Horus, which Crowley put in place of the old Last "
     "Judgement. A decisive new beginning; leave the past behind and step into the "
     "change.",
     ["Aeon", "Judgement", "Shin", "Horus", "Ra-Hoor-Khuit", "Hadit", "Nuit", "Stele"]),
    ("XXI", "The Universe", "The World", "ת", "Tau", 32, "Saturn", "Earth",
     ["completion", "synthesis", "the end of the matter", "the dance of the world"],
     "The Great Work accomplished and the dance that begins again. A matter reaches its "
     "conclusion; enjoy the completion and get ready for the next cycle.",
     ["Universe", "World", "Tau", "Saturn", "crystallisation"]),
]

# ---------------------------------------------------------- small cards
_SMALL = {
    # suit: [(n, title, attribution, keywords, meaning)]
    "Wands": [
        (2, "Dominion", "Mars in Aries", ["will", "boldness", "control"],
         "Fiery will in its first and strongest form. Take the initiative boldly; your "
         "drive can conquer, though it can also be overbearing."),
        (3, "Virtue", "Sun in Aries", ["integrity", "confidence", "established strength"],
         "Will is settled into strength and character. Things are founded well; proceed "
         "with honest confidence."),
        (4, "Completion", "Venus in Aries", ["settlement", "order", "work finished"],
         "The first fiery impulse is brought to order and rest. A project is completed; "
         "enjoy the stability, without forcing more."),
        (5, "Strife", "Saturn in Leo", ["conflict", "struggle", "competition"],
         "Heavy forces grind against fiery energy. Expect friction and struggle; "
         "perseverance gets through it."),
        (6, "Victory", "Jupiter in Leo", ["success", "triumph", "balanced energy"],
         "Energy in perfect balance brings success. You win this one; enjoy the result "
         "and share it."),
        (7, "Valour", "Mars in Leo", ["courage", "facing odds", "boldness without plan"],
         "Courage against the odds, though the forces are scattered. Fight for what "
         "matters, and organise yourself while you do it."),
        (8, "Swiftness", "Mercury in Sagittarius", ["speed", "messages", "rapid progress"],
         "Energy moving at the speed of light. News, travel or swift development; act "
         "quickly while the current runs."),
        (9, "Strength", "Moon in Sagittarius", ["resilience", "health", "steady power"],
         "Strength renewed by constant change, like the Moon. Recovery and staying power; "
         "keep going and you will win."),
        (10, "Oppression", "Saturn in Sagittarius", ["burden", "force misused", "pressure"],
         "Fire grown stiff and cruel, cut off from its spiritual source. Heavy pressure "
         "or overbearing force; lay down what you don't need to carry."),
    ],
    "Cups": [
        (2, "Love", "Venus in Cancer", ["harmony", "partnership", "joy"],
         "Love in its pure, harmonious form. A meeting of hearts or a happy partnership; "
         "be open and responsive."),
        (3, "Abundance", "Mercury in Cancer", ["plenty", "fertility", "celebration"],
         "The overflowing cup of plenty. Fruitful times and good company; enjoy them, "
         "remembering that plenty must be renewed."),
        (4, "Luxury", "Moon in Cancer", ["comfort", "pleasure", "a hint of stagnation"],
         "Pleasure settled and secure, with a seed of decay inside it. Enjoy the comfort, "
         "but don't let it make you complacent."),
        (5, "Disappointment", "Mars in Scorpio", ["loss", "frustration", "pleasure ended"],
         "Pleasure expected but not delivered. Loss or let-down; feel it, learn from it "
         "and look ahead."),
        (6, "Pleasure", "Sun in Scorpio", ["wellbeing", "harmony", "sexual vitality"],
         "Water in harmonious motion: pleasure in the sense of wellbeing. Enjoy health, "
         "ease and natural attraction."),
        (7, "Debauch", "Venus in Scorpio", ["excess", "addiction", "illusion"],
         "Pleasure rotted by excess and illusion. Beware of indulgence, self-deception or "
         "a situation that poisons you slowly."),
        (8, "Indolence", "Saturn in Pisces", ["weariness", "abandoned effort", "stagnation"],
         "Stagnant water: effort without energy behind it. Something has gone flat; rest, "
         "then let it go or change course."),
        (9, "Happiness", "Jupiter in Pisces", ["contentment", "wishes fulfilled", "wellbeing"],
         "Water at its most balanced and benign. Happiness and fulfilment; a wish may come "
         "true."),
        (10, "Satiety", "Mars in Pisces", ["fullness", "completion", "restlessness"],
         "The cup filled to the brim and beginning to spill. Success that has reached its "
         "limit; time to pour it into something new."),
    ],
    "Swords": [
        (2, "Peace", "Moon in Libra", ["truce", "balance", "calm after quarrel"],
         "Opposing thoughts held in balance. A calm settles; restore harmony, while "
         "remembering that the peace is a balance, not a solution."),
        (3, "Sorrow", "Saturn in Libra", ["grief", "melancholy", "deep understanding"],
         "The mind darkened by grief. Sadness or separation; through it comes a deeper, "
         "sober understanding."),
        (4, "Truce", "Jupiter in Libra", ["rest", "compromise", "retreat"],
         "A pause in the conflict: convention and compromise. Rest and regroup; a truce "
         "holds for now."),
        (5, "Defeat", "Venus in Aquarius", ["loss", "weakness", "undermined effort"],
         "The intellect weakened by sentiment. Failure or loss of nerve; accept it and "
         "rebuild with clear thinking."),
        (6, "Science", "Mercury in Aquarius", ["understanding", "method", "objectivity"],
         "Intelligence in balance: knowledge and clear method. Study, analyse and work "
         "things out; the answer is reachable."),
        (7, "Futility", "Moon in Aquarius", ["half-measures", "wavering", "vain effort"],
         "Effort that wavers and gives way. Plans may come to nothing; don't settle for "
         "half-hearted compromise."),
        (8, "Interference", "Jupiter in Gemini", ["obstacles", "distraction", "bad luck"],
         "Purpose scattered by small hindrances. Delays and distraction; persist, and "
         "bring your thinking back to one point."),
        (9, "Cruelty", "Mars in Gemini", ["anxiety", "despair", "the mind turned against itself"],
         "The mind wounded by fear and violence. Worry, guilt or harshness; look at the "
         "source honestly and seek help if you need it."),
        (10, "Ruin", "Sun in Gemini", ["collapse", "intellect run wild", "an ending"],
         "Reason pushed to its breaking point. Plans collapse; clear the wreckage and "
         "start again from the ground."),
    ],
    "Disks": [
        (2, "Change", "Jupiter in Capricorn", ["flux", "adaptability", "harmony of change"],
         "The constant exchange that keeps the world alive. Flux and adjustment; stay "
         "flexible and juggle well."),
        (3, "Works", "Mars in Capricorn", ["construction", "skill", "teamwork"],
         "Material work taking definite shape. Build, plan and cooperate; effort is "
         "turning into something solid."),
        (4, "Power", "Sun in Capricorn", ["security", "law", "consolidation"],
         "Earth in stable, fortified form. Security and established power; guard what "
         "you have, but don't wall yourself in."),
        (5, "Worry", "Mercury in Taurus", ["strain", "financial anxiety", "pressure"],
         "Stability disturbed: worry and strain. Money or health may press; find the "
         "pattern in the problem and work steadily."),
        (6, "Success", "Moon in Taurus", ["achievement", "harmony", "temporary gain"],
         "Material success in harmony. Things go well; enjoy it, knowing success, like the "
         "Moon, waxes and wanes."),
        (7, "Failure", "Saturn in Taurus", ["stagnation", "unrewarded labour", "inertia"],
         "Effort smothered by inertia. Work that doesn't pay off yet; reassess, and don't "
         "throw good effort after bad."),
        (8, "Prudence", "Sun in Virgo", ["patience", "careful cultivation", "skill"],
         "Intelligence applied patiently to material things. Plan carefully and tend the "
         "work; slow growth brings a good harvest."),
        (9, "Gain", "Venus in Virgo", ["good fortune", "material increase", "comfort"],
         "Good luck in material affairs. Gain and comfort; enjoy them and manage them well."),
        (10, "Wealth", "Mercury in Virgo", ["riches", "completion", "the need to circulate"],
         "Wealth piled to its limit, which must now move. Material completion; put "
         "resources back to work rather than hoarding them."),
    ],
}

_ACES = {
    "Wands": ("Root of the Powers of Fire", ["force", "inspiration", "energy",
                                              "a beginning of will"],
              "Raw fiery energy, the seed of will and inspiration. A powerful new impulse; "
              "act on it."),
    "Cups": ("Root of the Powers of Water", ["love", "receptivity", "fertility",
                                              "emotional fulfilment"],
             "The Holy Grail: the root of love and receptive joy. An emotional beginning, "
             "new love or a creative gift."),
    "Swords": ("Root of the Powers of Air", ["clarity", "invoked force", "truth",
                                              "decisive thought"],
               "The sword of mind that cuts through confusion. A clear idea, a decision or "
               "a breakthrough; use it wisely."),
    "Disks": ("Root of the Powers of Earth", ["material gain", "foundation", "stability",
                                               "the seed of form"],
              "Earth as the shining seed of all form. Material opportunity, health or a "
              "solid foundation to build on."),
}

_COURTS = {
    # (rank, suit): (zodiac rule, keywords, meaning)
    ("Knight", "Wands"): ("20° Scorpio – 20° Sagittarius", ["fiery action", "impetuous",
                          "generous"],
                          "Fire of Fire: swift, generous and fierce, but quick to burn out. "
                          "Bold action; sustain it to finish what you start."),
    ("Queen", "Wands"): ("20° Pisces – 20° Aries", ["magnetism", "warmth", "adaptability"],
                         "Water of Fire: steady, magnetic authority with a generous heart. "
                         "Lead with warmth; beware of pride."),
    ("Prince", "Wands"): ("20° Cancer – 20° Leo", ["daring", "speed", "noble energy"],
                          "Air of Fire: swift, strong and romantic, sometimes violent. "
                          "Daring ventures; keep your energy aimed."),
    ("Princess", "Wands"): ("Throne of the Ace of Wands", ["brilliance", "enthusiasm",
                            "daring"],
                            "Earth of Fire: brilliant, bold and individual. Begin "
                            "something new with passion and courage."),
    ("Knight", "Cups"): ("20° Aquarius – 20° Pisces", ["grace", "romance", "idealism"],
                         "Fire of Water: graceful, romantic and quick to respond. A new "
                         "feeling or offer; keep idealism in touch with reality."),
    ("Queen", "Cups"): ("20° Gemini – 20° Cancer", ["reflection", "intuition", "dreams"],
                        "Water of Water: a perfect mirror who shows others themselves. "
                        "Listen to your intuition; know your own feelings too."),
    ("Prince", "Cups"): ("20° Libra – 20° Scorpio", ["subtlety", "secret passion",
                         "artistry"],
                         "Air of Water: subtle, artistic and intense beneath a calm "
                         "surface. Use deep feeling creatively, not secretly."),
    ("Princess", "Cups"): ("Throne of the Ace of Cups", ["gentleness", "imagination",
                           "kindness"],
                           "Earth of Water: gentle, dreamy and kind. Romance, imagination "
                           "or the start of an emotional journey."),
    ("Knight", "Swords"): ("20° Taurus – 20° Gemini", ["attack", "skill", "focused will"],
                           "Fire of Air: the charge of a focused idea. Act decisively and "
                           "intelligently; avoid rashness."),
    ("Queen", "Swords"): ("20° Virgo – 20° Libra", ["perception", "clarity",
                          "liberation from illusion"],
                          "Water of Air: keen perception that cuts away masks. See clearly "
                          "and speak truthfully."),
    ("Prince", "Swords"): ("20° Capricorn – 20° Aquarius", ["intellect", "ideas",
                           "restless analysis"],
                           "Air of Air: pure intellect, full of ideas and plans. Think it "
                           "through, but decide and act."),
    ("Princess", "Swords"): ("Throne of the Ace of Swords", ["vigilance", "practical wisdom",
                             "conflict resolved"],
                             "Earth of Air: firm, practical and fiercely just. Defend what "
                             "is right and settle the dispute."),
    ("Knight", "Disks"): ("20° Leo – 20° Virgo", ["labour", "patience", "the harvest"],
                          "Fire of Earth: the farmer at harvest. Steady, practical work "
                          "pays off; patience is required."),
    ("Queen", "Disks"): ("20° Sagittarius – 20° Capricorn", ["nurture", "fertility",
                         "practicality"],
                         "Water of Earth: generous, practical and quietly ambitious. Tend "
                         "your resources and your people; growth follows."),
    ("Prince", "Disks"): ("20° Aries – 20° Taurus", ["endurance", "competence",
                          "steady growth"],
                          "Air of Earth: energetic, skilled and persistent in practical "
                          "matters. Work steadily; build something that lasts."),
    ("Princess", "Disks"): ("Throne of the Ace of Disks", ["potential", "gestation",
                            "new life"],
                            "Earth of Earth: pregnant with possibility, about to bring "
                            "something forth. Nurture the new beginning."),
}

ROMAN = ["0", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII",
         "XIII", "XIV", "XV", "XVI", "XVII", "XVIII", "XIX", "XX", "XXI"]
SUITS = ["Wands", "Cups", "Swords", "Disks"]
NUM_NAMES = {1: "Ace", 2: "Two", 3: "Three", 4: "Four", 5: "Five", 6: "Six",
             7: "Seven", 8: "Eight", 9: "Nine", 10: "Ten"}


def _build() -> list[Card]:
    deck: list[Card] = []
    for i, (num, name, old, heb, hname, path, attr, elem, kw, meaning, terms) in enumerate(_MAJORS):
        note = f"Formerly called {old}." if old else ""
        if num == "IV":
            note = ("Takes Tzaddi rather than He: Crowley swapped the Emperor and the Star "
                    "following Liber AL I:57.")
        if num == "XVII":
            note = "Takes He rather than Tzaddi, following Liber AL I:57."
        deck.append(Card(
            id=f"atu-{i}", name=name, arcana="major", number=num, title=name,
            hebrew=heb, hebrew_name=hname, path=path, attribution=attr, element=elem,
            keywords=kw, meaning=meaning, note=note,
            search=[name.replace("The ", ""), f"Atu {num}", hname] + terms))
    for suit in SUITS:
        elem = SUIT_ELEMENT[suit]
        title, kw, meaning = _ACES[suit]
        deck.append(Card(
            id=f"{suit.lower()}-1", name=f"Ace of {suit}", arcana="minor", number="Ace",
            suit=suit, title=title, attribution=elem, element=elem, sephira=1,
            keywords=kw, meaning=meaning,
            search=[f"Ace of {suit}", title, suit]))
        for n, t, attr, kw, meaning in _SMALL[suit]:
            deck.append(Card(
                id=f"{suit.lower()}-{n}", name=f"{NUM_NAMES[n]} of {suit}", arcana="minor",
                number=str(n), suit=suit, title=t, attribution=attr, element=elem,
                sephira=n, keywords=kw, meaning=meaning,
                note=f"The Lord of {t}. {SEPHIROTH[n - 1]} in {elem}.",
                search=[f"Lord of {t}", f"{NUM_NAMES[n]} of {suit}", t]))
        for rank in ("Knight", "Queen", "Prince", "Princess"):
            rule, kw, meaning = _COURTS[(rank, suit)]
            sub = COURT_ELEMENT[rank]
            deck.append(Card(
                id=f"{suit.lower()}-{rank.lower()}", name=f"{rank} of {suit}",
                arcana="minor", number=rank, suit=suit, title=f"{sub} of {elem}",
                attribution=elem, element=elem, sephira=COURT_SEPHIRA[rank],
                keywords=kw, meaning=meaning, note=f"Rules {rule}.",
                search=[f"{rank} of {suit}", f"{sub} of {elem}"]))
    return deck


DECK: list[Card] = _build()
BY_ID = {c.id: c for c in DECK}


# ----------------------------------------------------- elemental dignity
CONTRARY = {frozenset(("Fire", "Water")), frozenset(("Air", "Earth"))}


def relation(a: str, b: str) -> str:
    if a == b:
        return "strong"          # same element strengthens
    pair = frozenset((a, b))
    if pair in CONTRARY:
        return "contrary"        # weakens
    return "friendly"            # Fire/Air and Water/Earth actively; others mildly


def dignity(card: Card, left: Card | None, right: Card | None) -> tuple[str, str]:
    """Elemental dignity of a card from its neighbours, as used with the Thoth
    deck in place of reversed cards. Returns (verdict, explanation)."""
    rels = [relation(card.element, n.element) for n in (left, right) if n is not None]
    if not rels:
        return "neutral", "No neighbours to modify it."
    if all(r == "contrary" for r in rels):
        return "ill-dignified", (f"Both neighbours oppose its {card.element}: its force is "
                                 "weakened or turned to its difficult side.")
    if "contrary" in rels and len(rels) == 2:
        other = rels[0] if rels[1] == "contrary" else rels[1]
        if other == "contrary":
            return "ill-dignified", "Weakened by its neighbours."
        return "mixed", ("One neighbour supports it and one opposes it: the meaning holds, "
                         "but with tension.")
    if "contrary" in rels:
        return "ill-dignified", f"Its neighbour opposes its {card.element}: weakened."
    if all(r == "strong" for r in rels):
        return "well-dignified", "Its neighbours share its element: greatly strengthened."
    return "well-dignified", "Its neighbours are friendly to its element: strengthened."
