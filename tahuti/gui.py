"""Tahuti – a Thoth tarot companion. Qt interface."""
from __future__ import annotations

import html
import re
import secrets
import sys
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSettings, Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QColor, QFont, QIcon, QPainter, QPalette, QPen
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog,
                               QDialogButtonBox, QFileDialog, QHBoxLayout,
                               QInputDialog, QLabel, QLineEdit, QListWidget,
                               QListWidgetItem, QMainWindow, QMessageBox,
                               QPlainTextEdit, QPushButton, QSizePolicy,
                               QSplitter, QTabWidget, QTextBrowser,
                               QVBoxLayout, QWidget)

from . import library as lib
from . import oracle
from .cards import BY_ID, DECK, PATHS, SEPHIROTH, SUITS, Card, dignity
from .faces import DECK_IMAGES, draw_back, draw_card
from .journal import Journal, Reading
from .spreads import BY_KEY, SPREADS
from .support import add_support_actions
from .calculator import CalculatorDialog
from .chartview import ChartDialog
from .thelemic import thelemic_date

APP_NAME = "Tahuti"
APP_ID = "tahuti"
HERE = Path(__file__).resolve().parent
ICON = HERE / "icons" / "tahuti.svg"
GOLD = "#d9b44a"
CARD_RATIO = 1.6  # height / width


def app_icon() -> QIcon:
    return QIcon(str(ICON)) if ICON.exists() else QIcon.fromTheme("view-calendar-tasks")


def apply_dark(app: QApplication) -> None:
    app.setStyle("Fusion")
    pal = QPalette()
    for role, c in {
        QPalette.Window: "#1d1b24", QPalette.WindowText: "#efeae0",
        QPalette.Base: "#16141c", QPalette.AlternateBase: "#221f2b",
        QPalette.Text: "#efeae0", QPalette.Button: "#2b2835",
        QPalette.ButtonText: "#efeae0", QPalette.BrightText: "#ffffff",
        QPalette.Highlight: "#7a5bd1", QPalette.HighlightedText: "#ffffff",
        QPalette.ToolTipBase: "#2b2835", QPalette.ToolTipText: "#efeae0",
        QPalette.PlaceholderText: "#8a8496", QPalette.Link: GOLD,
        QPalette.Mid: "#3a3646", QPalette.Dark: "#0f0e13", QPalette.Light: "#4a4558",
    }.items():
        pal.setColor(role, QColor(c))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        pal.setColor(QPalette.Disabled, role, QColor("#6e6878"))
    app.setPalette(pal)


# ------------------------------------------------------------------ widgets
class CardView(QWidget):
    """One card, drawn at whatever size the widget is."""

    def __init__(self, card: Card | None = None):
        super().__init__()
        self.card = card
        self.setMinimumSize(180, 288)

    def set_card(self, card):
        self.card = card
        self.update()

    def paintEvent(self, _):
        if not self.card:
            return
        p = QPainter(self)
        h = self.height() - 4
        w = min(self.width() - 4, h / CARD_RATIO)
        h = w * CARD_RATIO
        r = QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)
        draw_card(p, r, self.card)


class TreeView(QWidget):
    """The Tree of Life with the card's path or Sephira lit."""
    POS = {1: (0.5, 0.05), 2: (0.85, 0.17), 3: (0.15, 0.17), 4: (0.85, 0.40),
           5: (0.15, 0.40), 6: (0.5, 0.52), 7: (0.85, 0.72), 8: (0.15, 0.72),
           9: (0.5, 0.83), 10: (0.5, 0.96)}

    def __init__(self):
        super().__init__()
        self.card: Card | None = None
        self.setMinimumSize(170, 280)

    def set_card(self, card):
        self.card = card
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w, h = self.width(), self.height()
        tw = min(w, h * 0.62)
        ox = (w - tw) / 2

        def pt(n):
            x, y = self.POS[n]
            return QPointF(ox + x * tw, 8 + y * (h - 16))
        lit_path = self.card.path if self.card and self.card.path else 0
        lit_seph = self.card.sephira if self.card and not self.card.path else 0
        dim = QColor("#4a4558")
        for num, (a, b) in PATHS.items():
            on = num == lit_path
            p.setPen(QPen(QColor(self.card.colour) if on else dim, 5 if on else 2))
            p.drawLine(pt(a), pt(b))
        r = tw * 0.075
        f = QFont(self.font())
        f.setPixelSize(max(7, int(r * 0.8)))
        p.setFont(f)
        for n in range(1, 11):
            on = n == lit_seph or (lit_path and n in PATHS[lit_path])
            p.setPen(QPen(QColor(GOLD) if on else dim, 2))
            p.setBrush(QColor(self.card.colour) if n == lit_seph else QColor("#16141c"))
            p.drawEllipse(pt(n), r, r)
            p.setPen(QColor("#efeae0") if on else QColor("#8a8496"))
            p.drawText(QRectF(pt(n).x() - r, pt(n).y() - r, 2 * r, 2 * r), Qt.AlignCenter, str(n))


class Table(QWidget):
    """The reading: cards laid out in the spread's positions."""
    clicked = Signal(int)

    def __init__(self):
        super().__init__()
        self.spread = BY_KEY["three"]
        self.cards: list = []
        self.revealed = 0
        self.selected = -1
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMinimumSize(420, 360)

    def _layout(self):
        pos = self.spread.positions
        maxx = max(x for _, _, x, _ in pos) + 1
        maxy = max(y for _, _, _, y in pos) + 1
        lab = 22
        cw = min((self.width() - 20) / maxx, (self.height() - 20) / (maxy * CARD_RATIO + 0.0)
                 * (1 - lab / max(1, self.height())))
        cw = min(cw, 220)
        ch = cw * CARD_RATIO
        tw, th = maxx * cw, maxy * ch
        ox, oy = (self.width() - tw) / 2, (self.height() - th - lab) / 2
        rects = []
        for i, (_, _, x, y) in enumerate(pos):
            r = QRectF(ox + x * cw, oy + y * ch, cw * 0.94, ch * 0.94)
            if self.spread.key == "celtic" and i == 1:
                c = rects[0].center()          # the crossing card lies sideways
                rw, rh = ch * 0.8, cw * 0.8    # over the Present card
                r = QRectF(c.x() - rw / 2, c.y() - rh / 2, rw, rh)
            rects.append(r)
        return rects, lab

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rects, lab = self._layout()
        small = QFont(self.font())
        small.setPointSizeF(small.pointSizeF() * 0.85)
        for i, r in enumerate(rects):
            label = self.spread.positions[i][0]
            card = self.cards[i] if i < len(self.cards) else None
            sideways = r.width() > r.height()
            if sideways:
                p.save()
                p.translate(r.center())
                p.rotate(90)
                rr = QRectF(-r.height() / 2, -r.width() / 2, r.height(), r.width())
            else:
                rr = r
            if card is None:
                p.setPen(QPen(QColor("#3a3646"), 1.5, Qt.DashLine))
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(rr, rr.width() * 0.06, rr.width() * 0.06)
            elif i < self.revealed:
                draw_card(p, rr, card, selected=(i == self.selected))
            else:
                draw_back(p, rr)
            if sideways:
                p.restore()
            p.setFont(small)
            p.setPen(QColor(GOLD) if i == self.selected else QColor("#8a8496"))
            if not sideways:
                p.drawText(QRectF(r.left() - 10, r.bottom() + 2, r.width() + 20, lab),
                           Qt.AlignHCenter | Qt.AlignTop, label)

    def mousePressEvent(self, e):
        rects, _ = self._layout()
        # the crossing card sits on top, so test it first
        order = [1] + [i for i in range(len(rects)) if i != 1] if self.spread.key == "celtic" \
            else range(len(rects))
        for i in order:
            if rects[i].contains(e.position()) and i < len(self.cards) and i < self.revealed:
                self.selected = i
                self.clicked.emit(i)
                self.update()
                return


# --------------------------------------------------------------- details
def card_html(card: Card, lib_: lib.Library, extra: str = "", passages: int = 4) -> str:
    e = html.escape
    rows = []
    if card.arcana == "major":
        rows += [("Atu", card.number), ("Hebrew letter", f"\u200e{card.hebrew_name}  \u200e{card.hebrew}\u200e"),
                 ("Path", f"{card.path}: {SEPHIROTH[PATHS[card.path][0] - 1]} – "
                          f"{SEPHIROTH[PATHS[card.path][1] - 1]}"),
                 ("Attribution", f"{card.glyph} {card.attribution}".strip())]
    else:
        rows += [("Suit", f"{card.suit} ({card.element})"),
                 ("Title", card.title),
                 ("Sephira", f"{card.sephira} {SEPHIROTH[card.sephira - 1]}")]
        if " in " in card.attribution:
            rows.append(("Decan", f"{card.glyph}  {card.attribution}"))
    t = "".join(f"<tr><td style='color:#8a8496;padding-right:12px'>{e(a)}</td>"
                f"<td>{e(b)}</td></tr>" for a, b in rows)
    kw = " · ".join(e(k) for k in card.keywords)
    out = [f"<h2 style='margin-bottom:2px'>{e(card.name)}</h2>",
           f"<div style='color:{GOLD}'>{e(card.title if card.arcana == 'minor' else '')}</div>",
           extra,
           f"<table>{t}</table>",
           f"<p><i>{kw}</i></p>",
           f"<p>{e(card.meaning)}</p>"]
    if card.note:
        out.append(f"<p style='color:#b9b2c6'>{e(card.note)}</p>")
    out.append("<h3>In your books</h3>")
    if not lib_.books:
        out.append("<p style='color:#8a8496'>Import your copies of Crowley's books in the "
                   "Library tab and the passages about this card will appear here.</p>")
    else:
        hits = lib_.search(card.search, limit=passages)
        if not hits:
            out.append("<p style='color:#8a8496'>No passages found.</p>")
        for _, ps in hits:
            b = lib_.book(ps.book)
            where = e(b.title) + (f", p. {ps.page}" if ps.page else "")
            out.append(f"<p><a href='passage:{ps.book}:{ps.index}'><b>{where}</b></a><br>"
                       f"{e(lib.snippet(ps.text, card.search))}</p>")
        out.append(f"<p><a href='search:{card.id}'>All passages about {e(card.name)} →</a></p>")
    return "\n".join(out)


class PassageDialog(QDialog):
    def __init__(self, lib_: lib.Library, book_id: str, index: int, parent=None):
        super().__init__(parent)
        b = lib_.book(book_id)
        self.setWindowTitle(b.title if b else "Passage")
        self.resize(720, 640)
        lay = QVBoxLayout(self)
        view = QTextBrowser()
        lay.addWidget(view)
        ps = lib_.passages(b)
        lo, hi = max(0, index - 6), min(len(ps), index + 7)
        parts = []
        for p in ps[lo:hi]:
            style = f"background:#2e2840;border-left:3px solid {GOLD};padding:6px" \
                if p.index == index else ""
            page = f"<span style='color:#8a8496'>[p. {p.page}]</span> " if p.page else ""
            parts.append(f"<p id='p{p.index}' style='{style}'>{page}{html.escape(p.text)}</p>")
        view.setHtml("".join(parts))
        view.scrollToAnchor(f"p{index}")
        bb = QDialogButtonBox(QDialogButtonBox.Close)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)


# ------------------------------------------------------ AI interpretation
class _AiProbe(QThread):
    """Asks Ollama which models it has, off the interface thread."""
    done = Signal(dict)

    def __init__(self, client: oracle.Ollama, parent=None):
        super().__init__(parent)
        self.client = client

    def run(self):
        self.done.emit(self.client.status())


class _AiStream(QThread):
    piece = Signal(str)
    failed = Signal(str)

    def __init__(self, client: oracle.Ollama, messages: list, model: str, parent=None):
        super().__init__(parent)
        self.client, self.messages, self.model = client, messages, model

    def run(self):
        try:
            for t in self.client.chat_stream(self.messages, self.model):
                if self.isInterruptionRequested():
                    break
                self.piece.emit(t)
        except oracle.OllamaError as e:
            self.failed.emit(str(e))


def desktop_sources(lib_: lib.Library, cards: list) -> list[oracle.Source]:
    """For each card, the best passages naming it in the imported books."""
    per, width = oracle.source_budget(len(cards))
    out, seen = [], set()
    for c in cards:
        terms = [t for t in c.search if t] or [c.name]
        got = 0
        for _, ps in lib_.search(terms, limit=per * 4):
            if got >= per:
                break
            if (ps.book, ps.index) in seen or len(ps.text) < 80:
                continue
            seen.add((ps.book, ps.index))
            got += 1
            b = lib_.book(ps.book)
            out.append(oracle.Source(len(out) + 1, b.title if b else "?", ps.page,
                                     oracle.excerpt(ps.text, terms, width), c.name, ps.book,
                                     ps.index))
    return out


def interp_html(text: str, sources: list[oracle.Source], done: bool) -> str:
    e = html.escape
    src = {s.n: s for s in sources}

    def cite(m):
        s_ = src.get(int(m.group(1)))
        return (f"<a href='passage:{s_.book_id}:{s_.index}'>[{s_.n}]</a>" if s_ else m.group(0))

    paras = [p.strip() for p in e(text).split("\n\n") if p.strip()]
    out = []
    for p in paras:
        p = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", p).replace("\n", "<br>")
        p = re.sub(r"\[(\d+)\]", cite, p)
        out.append(f"<p>{p}</p>")
    if done:
        cited = {int(n) for n in re.findall(r"\[(\d+)\]", text)}
        used = [x for x in sources if x.n in cited]
        if used:
            out.append("<h3>Sources</h3>")
            out += [f"<p style='color:#b9b2c6'>[{x.n}] <a href='passage:{x.book_id}:{x.index}'>"
                    f"{e(x.title)}</a>{f', p. {x.page}' if x.page else ''} · for {e(x.card)}</p>"
                    for x in used]
    return "".join(out) or "<p style='color:#8a8496'>Reading the passages in your books…</p>"


class InterpretDialog(QDialog):
    """Streams a reading's interpretation from Ollama, and saves it as notes."""

    def __init__(self, win: "MainWindow", messages: list, sources: list, status: dict):
        super().__init__(win)
        self.win, self.messages, self.sources = win, messages, sources
        self.text, self.error, self.worker = "", "", None
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setWindowTitle("Interpretation")
        self.resize(640, 720)
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        self.model = QComboBox()
        self.model.addItems(status["models"])
        self.model.setCurrentText(win.settings_model() or status["model"])
        self.model.currentTextChanged.connect(win.set_settings_model)
        self.go = QPushButton("Stop")
        self.go.clicked.connect(self.toggle)
        top.addWidget(QLabel("Model"))
        top.addWidget(self.model, 1)
        top.addWidget(self.go)
        lay.addLayout(top)
        self.view = QTextBrowser()
        self.view.setOpenLinks(False)
        self.view.anchorClicked.connect(win._link)
        lay.addWidget(self.view, 1)
        self.note = QLabel("Interpreted on this computer by your local model. It can be wrong; "
                           "the cited passages are from your own books.")
        self.note.setWordWrap(True)
        self.note.setForegroundRole(QPalette.PlaceholderText)
        lay.addWidget(self.note)
        bb = QDialogButtonBox(QDialogButtonBox.Close)
        self.save = bb.addButton("Save to journal", QDialogButtonBox.AcceptRole)
        self.save.setEnabled(False)
        self.save.clicked.connect(self.save_notes)
        bb.rejected.connect(self.close)
        lay.addWidget(bb)
        self.start()

    def start(self):
        self.text, self.error = "", ""
        self.save.setEnabled(False)
        self.go.setText("Stop")
        self.worker = _AiStream(self.win.ai, self.messages, self.model.currentText(), self)
        self.worker.piece.connect(self._piece)
        self.worker.failed.connect(self._failed)
        self.worker.finished.connect(self._finished)
        self.worker.start()
        self._paint(False)

    def toggle(self):
        if self.worker and self.worker.isRunning():
            self.worker.requestInterruption()
        else:
            self.start()

    def _piece(self, t: str):
        self.text += t
        self._paint(False)

    def _failed(self, msg: str):
        self.error = msg

    def _finished(self):
        self.go.setText("Interpret again")
        self.save.setEnabled(bool(self.text.strip()))
        self._paint(True)

    def _paint(self, done: bool):
        err = (f"<p style='color:#e0503f'>{html.escape(self.error)}</p>" if self.error else "")
        self.view.setHtml(err + interp_html(self.text, self.sources, done))
        bar = self.view.verticalScrollBar()
        if not done:
            bar.setValue(bar.maximum())

    def save_notes(self):
        notes = oracle.notes_text(self.text, self.sources, self.model.currentText())
        self.win.save_interpretation(notes)
        self.save.setEnabled(False)
        self.save.setText("Saved")

    def closeEvent(self, ev):
        if self.worker and self.worker.isRunning():
            self.worker.requestInterruption()
            self.worker.wait(3000)
        super().closeEvent(ev)


# ------------------------------------------------------------ main window
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.lib = lib.Library()
        self.journal = Journal()
        self.current_reading: Reading | None = None
        self.ai = oracle.Ollama()
        self.ai_status: dict = {"available": False, "models": [], "model": ""}
        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(app_icon())
        self.resize(1280, 820)
        self.tabs = QTabWidget()
        self.tabs.addTab(self._reading_tab(), "Reading")
        self.tabs.addTab(self._cards_tab(), "Cards")
        self.tabs.addTab(self._library_tab(), "Library")
        self.tabs.addTab(self._journal_tab(), "Journal")
        self.setCentralWidget(self.tabs)
        self.date_lbl = QLabel()
        self.statusBar().addPermanentWidget(self.date_lbl)
        self._tick_date()
        QTimer(self, interval=60000, timeout=self._tick_date).start()
        d = self.menuBar().addMenu("&Deck")
        a = QAction("Use My Own Card Images…", self)
        a.triggered.connect(self.choose_deck)
        d.addAction(a)
        self.symbolic_act = QAction("Use Symbolic Faces", self)
        self.symbolic_act.triggered.connect(self.use_symbolic)
        self.symbolic_act.setEnabled(DECK_IMAGES.active)
        d.addAction(self.symbolic_act)
        t = self.menuBar().addMenu("&Tools")
        a = QAction("Thelemic Date Calculator…", self)
        a.triggered.connect(self.open_calculator)
        t.addAction(a)
        a = QAction("Astrological Chart…", self)
        a.triggered.connect(self.open_chart)
        t.addAction(a)
        m = self.menuBar().addMenu("&Help")
        a = QAction("About", self)
        a.triggered.connect(self.about)
        m.addAction(a)
        add_support_actions(m, self, APP_NAME)
        self.check_ai()
        QApplication.instance().aboutToQuit.connect(self._finish_check)

    # ------------------------------------------------------------- ollama
    def _finish_check(self):
        """Qt crashes the app if it quits in the middle of a check for Ollama (Windows
        takes about 2 seconds to say that it isn't there)."""
        self._probe.wait(5000)

    def check_ai(self):
        """Look for Ollama in the background; the Interpret button shows if it's there."""
        if getattr(self, "_probe", None) and self._probe.isRunning():
            return
        self._probe = _AiProbe(self.ai, self)
        self._probe.done.connect(self._ai_checked)
        self._probe.start()

    def _ai_checked(self, st: dict):
        self.ai_status = st
        self.interp_btn.setVisible(st["available"])
        self.interp_btn.setToolTip(f"Interpret the reading with {st['model']} through Ollama, "
                                   "using passages from your library" if st["available"] else "")

    def settings_model(self) -> str:
        return str(QSettings(APP_ID, APP_ID).value("ollama/model", "") or "")

    def set_settings_model(self, name: str):
        QSettings(APP_ID, APP_ID).setValue("ollama/model", name)

    def interpret(self):
        cards, s = self.table.cards, self.table.spread
        if not cards or self.table.revealed < len(cards):
            return
        if not self.ai_status["available"]:
            self.check_ai()
            QMessageBox.information(self, APP_NAME, "Ollama isn't running, or has no models. "
                                    "Start it"
                                    + (" (systemctl start ollama)" if sys.platform.startswith("linux") else "")
                                    + " and pull a model, such as "
                                    "“ollama pull qwen3:8b”.")
            return
        items = [{"card": c, "label": s.positions[i][0], "meaning": s.positions[i][1],
                  "dignity": self._dignity(i)} for i, c in enumerate(cards)]
        sources = desktop_sources(self.lib, cards)
        msgs = oracle.reading_messages(self.question.text(), s, items, sources,
                                       thelemic_date()[0])
        InterpretDialog(self, msgs, sources, self.ai_status).show()

    def save_interpretation(self, notes: str):
        r = self.current_reading
        if r is None:
            r = Reading(datetime.now().isoformat(timespec="minutes"), thelemic_date()[0],
                        self.question.text().strip(), self.table.spread.key,
                        [c.id for c in self.table.cards], notes)
            self.journal.add(r)
            self.current_reading = r
            self.save_btn.setEnabled(False)
        else:
            r.notes = (r.notes.rstrip() + "\n\n" + notes).strip()
            self.journal.save()
        self._fill_journal()
        self.statusBar().showMessage("Saved the interpretation to your journal", 3000)

    def _tick_date(self):
        short, long = thelemic_date()
        self.date_lbl.setText(short)
        self.date_lbl.setToolTip(long)

    def open_calculator(self):
        CalculatorDialog(self).exec()

    def open_chart(self):
        dlg = ChartDialog(self)
        dlg.card_chosen.connect(self.show_card)
        dlg.setAttribute(Qt.WA_DeleteOnClose)
        dlg.show()

    def choose_deck(self):
        folder = QFileDialog.getExistingDirectory(
            self, "Choose the folder with your card images",
            DECK_IMAGES.settings.get("folder", str(Path.home())))
        if not folder:
            return
        n = DECK_IMAGES.use_folder(folder)
        if n == 0:
            DECK_IMAGES.use_folder(None)
            QMessageBox.warning(self, APP_NAME, "No card pictures were recognised in that "
                                "folder. Name them like “00 Fool.jpg”, “Cups-03.jpg” or "
                                "“Queen of Disks.png”.")
        else:
            missing = 78 - n
            QMessageBox.information(
                self, APP_NAME, f"Matched {n} of 78 cards."
                + (f" The other {missing} keep their symbolic faces." if missing else ""))
        self.symbolic_act.setEnabled(DECK_IMAGES.active)
        self._redraw_cards()

    def use_symbolic(self):
        DECK_IMAGES.use_folder(None)
        self.symbolic_act.setEnabled(False)
        self._redraw_cards()

    def _redraw_cards(self):
        for w in (self.table, self.big_card):
            w.update()

    def about(self):
        QMessageBox.about(self, APP_NAME, f"<h3>{APP_NAME}</h3>"
                          "<p>A Thoth tarot companion: readings, correspondences and a "
                          "library of your own copies of Crowley's works.</p>"
                          "<p>The symbolic card faces and the meanings are original to "
                          "this app. If you own a deck's pictures, choose Deck › Use My Own "
                          "Card Images to show them instead. "
                          "Card titles and attributions follow <i>The Book of Thoth</i>. "
                          "Your books stay on your computer.</p>"
                          "<p>Charts use Astronomy Engine by Don Cross (MIT License).</p>")

    def _browser(self) -> QTextBrowser:
        b = QTextBrowser()
        b.setOpenLinks(False)
        b.anchorClicked.connect(self._link)
        return b

    def _link(self, url: QUrl):
        s = url.toString()
        if s.startswith("passage:"):
            _, bid, idx = s.split(":")
            PassageDialog(self.lib, bid, int(idx), self).exec()
        elif s.startswith("search:"):
            card = BY_ID[s.split(":", 1)[1]]
            self.tabs.setCurrentIndex(2)
            self.search_box.setText(", ".join(card.search))
            self.run_search()

    # ----------------------------------------------------------- reading
    def _reading_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        bar = QHBoxLayout()
        self.spread_combo = QComboBox()
        for s in SPREADS:
            self.spread_combo.addItem(s.name, s.key)
        self.spread_combo.setCurrentIndex(1)
        self.spread_combo.currentIndexChanged.connect(self._spread_changed)
        self.question = QLineEdit()
        self.question.setPlaceholderText("Your question (optional)")
        draw = QPushButton("Shuffle and draw")
        draw.setMinimumHeight(36)
        draw.setStyleSheet("QPushButton { background:#5b3fb0; color:white; font-weight:bold; "
                           "padding: 0 18px; }")
        draw.clicked.connect(self.draw)
        self.save_btn = QPushButton("Save to journal")
        self.save_btn.setEnabled(False)
        self.save_btn.clicked.connect(self.save_reading)
        self.interp_btn = QPushButton("Interpret")
        self.interp_btn.setEnabled(False)
        self.interp_btn.setVisible(False)
        self.interp_btn.clicked.connect(self.interpret)
        for x in (QLabel("Spread"), self.spread_combo, self.question, draw, self.save_btn,
                  self.interp_btn):
            bar.addWidget(x, 1 if x is self.question else 0)
        lay.addLayout(bar)
        self.spread_about = QLabel()
        self.spread_about.setForegroundRole(QPalette.PlaceholderText)
        self.spread_about.setWordWrap(True)
        lay.addWidget(self.spread_about)
        split = QSplitter()
        self.table = Table()
        self.table.clicked.connect(self._card_clicked)
        split.addWidget(self.table)
        self.reading_info = self._browser()
        self.reading_info.setMinimumWidth(380)
        split.addWidget(self.reading_info)
        split.setSizes([860, 420])
        lay.addWidget(split, 1)
        self._spread_changed()
        return w

    def _spread_changed(self):
        s = BY_KEY[self.spread_combo.currentData()]
        self.table.spread = s
        self.table.cards = []
        self.table.revealed = 0
        self.table.selected = -1
        self.spread_about.setText(s.about)
        self.save_btn.setEnabled(False)
        self.interp_btn.setEnabled(False)
        self.reading_info.setHtml(
            "<p style='color:#8a8496'>Think of your question, then press "
            "<b>Shuffle and draw</b>. Click any card to read about it.</p>")
        self.table.update()

    def draw(self):
        s = self.table.spread
        deck = list(DECK)
        secrets.SystemRandom().shuffle(deck)
        self.table.cards = deck[:len(s.positions)]
        self.table.revealed = 0
        self.table.selected = -1
        self.save_btn.setEnabled(True)
        self.interp_btn.setEnabled(False)
        self.current_reading = None
        self._reveal_timer = QTimer(self, interval=260)
        self._reveal_timer.timeout.connect(self._reveal_next)
        self._reveal_timer.start()
        self.table.update()

    def _reveal_next(self):
        self.table.revealed += 1
        self.table.update()
        if self.table.revealed >= len(self.table.cards):
            self._reveal_timer.stop()
            self.interp_btn.setEnabled(True)
            self._show_summary()

    def _dignity(self, i: int):
        cards, s = self.table.cards, self.table.spread
        if not s.dignities:
            return None
        left = cards[i - 1] if i > 0 else None
        right = cards[i + 1] if i + 1 < len(cards) else None
        return dignity(cards[i], left, right)

    def _show_summary(self):
        s = self.table.spread
        e = html.escape
        q = self.question.text().strip()
        out = [f"<h2>{e(s.name)}</h2>"]
        if q:
            out.append(f"<p><i>“{e(q)}”</i></p>")
        out.append(f"<p style='color:#8a8496'>{e(thelemic_date()[1])}</p>")
        elems = {}
        for i, card in enumerate(self.table.cards):
            label = s.positions[i][0]
            d = self._dignity(i)
            dig = f" <span style='color:{GOLD}'>({d[0]})</span>" if d and d[0] != "neutral" else ""
            out.append(f"<p><b>{e(label)}:</b> <a href='card:{i}'>{e(card.name)}</a>{dig}<br>"
                       f"<span style='color:#b9b2c6'>{e(', '.join(card.keywords[:3]))}</span></p>")
            elems[card.element] = elems.get(card.element, 0) + 1
        majors = sum(1 for c in self.table.cards if c.arcana == "major")
        bal = ", ".join(f"{k} {v}" for k, v in sorted(elems.items(), key=lambda x: -x[1]))
        out.append(f"<p style='color:#8a8496'>Elements: {e(bal)}. Atu: {majors} of "
                   f"{len(self.table.cards)}.</p>")
        if majors > len(self.table.cards) / 2:
            out.append("<p style='color:#b9b2c6'>Mostly Atu: forces larger than the "
                       "querent's own will are at work.</p>")
        self.reading_info.setHtml("".join(out))
        try:
            self.reading_info.anchorClicked.disconnect()
        except RuntimeError:
            pass
        self.reading_info.anchorClicked.connect(self._reading_link)

    def _reading_link(self, url: QUrl):
        s = url.toString()
        if s.startswith("card:"):
            i = int(s.split(":")[1])
            self.table.selected = i
            self.table.update()
            self._card_clicked(i)
        else:
            self._link(url)

    def _card_clicked(self, i: int):
        card = self.table.cards[i]
        label, meaning, _, _ = self.table.spread.positions[i]
        extra = f"<p><b>{html.escape(label)}</b> — {html.escape(meaning)}</p>"
        d = self._dignity(i)
        if d:
            extra += (f"<p><b style='color:{GOLD}'>{d[0].capitalize()}</b>: "
                      f"{html.escape(d[1])}</p>")
        extra += "<p><a href='summary:'>← Back to the whole reading</a></p>"
        self.reading_info.setHtml(card_html(card, self.lib, extra))
        try:
            self.reading_info.anchorClicked.disconnect()
        except RuntimeError:
            pass
        self.reading_info.anchorClicked.connect(
            lambda u: self._show_summary() if u.toString() == "summary:" else self._reading_link(u))

    def save_reading(self):
        if not self.table.cards:
            return
        r = Reading(datetime.now().isoformat(timespec="minutes"), thelemic_date()[0],
                    self.question.text().strip(), self.table.spread.key,
                    [c.id for c in self.table.cards])
        notes, ok = QInputDialog.getMultiLineText(self, "Save reading", "Notes (optional):")
        if not ok:
            return
        r.notes = notes
        self.journal.add(r)
        self.current_reading = r
        self._fill_journal()
        self.save_btn.setEnabled(False)
        self.statusBar().showMessage("Saved to your journal", 3000)

    # ------------------------------------------------------------- cards
    def _cards_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        self.card_list = QListWidget()
        self.card_list.setFixedWidth(230)
        groups = [("Atu (the Major Arcana)", [c for c in DECK if c.arcana == "major"])]
        groups += [(s, [c for c in DECK if c.suit == s]) for s in SUITS]
        for title, cards in groups:
            h = QListWidgetItem(title)
            h.setFlags(Qt.NoItemFlags)
            f = h.font()
            f.setBold(True)
            h.setFont(f)
            h.setForeground(QColor(GOLD))
            self.card_list.addItem(h)
            for c in cards:
                label = f"{c.number}  {c.name}" if c.arcana == "major" else \
                    (f"{c.name} – {c.title}" if c.number.isdigit() else c.name)
                it = QListWidgetItem("   " + label)
                it.setData(Qt.UserRole, c.id)
                self.card_list.addItem(it)
        self.card_list.currentItemChanged.connect(self._browse_card)
        lay.addWidget(self.card_list)
        mid = QVBoxLayout()
        self.big_card = CardView()
        self.big_card.setMinimumSize(260, 416)
        self.tree = TreeView()
        mid.addWidget(self.big_card, 3)
        mid.addWidget(self.tree, 2)
        mw = QWidget()
        mw.setLayout(mid)
        mw.setFixedWidth(300)
        lay.addWidget(mw)
        self.card_info = self._browser()
        lay.addWidget(self.card_info, 1)
        self.card_list.setCurrentRow(1)
        return w

    def _browse_card(self, it, _prev=None):
        cid = it.data(Qt.UserRole) if it else None
        if not cid:
            return
        c = BY_ID[cid]
        self.big_card.set_card(c)
        self.tree.set_card(c)
        self.card_info.setHtml(card_html(c, self.lib, passages=8))

    def show_card(self, cid: str):
        for i in range(self.card_list.count()):
            if self.card_list.item(i).data(Qt.UserRole) == cid:
                self.card_list.setCurrentRow(i)
                self.tabs.setCurrentIndex(1)
                self.raise_()
                self.activateWindow()
                return

    # ----------------------------------------------------------- library
    def _library_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        left = QVBoxLayout()
        left.addWidget(QLabel("<b>Your books</b>"))
        self.book_list = QListWidget()
        self.book_list.currentItemChanged.connect(self._book_selected)
        left.addWidget(self.book_list, 1)
        row = QHBoxLayout()
        for text, fn in (("Import…", self.import_books), ("Rename…", self.rename_book),
                         ("Remove", self.remove_book)):
            b = QPushButton(text)
            b.clicked.connect(fn)
            row.addWidget(b)
        left.addLayout(row)
        self.al_check = QCheckBox("This is Liber AL vel Legis")
        self.al_check.toggled.connect(self._set_al)
        left.addWidget(self.al_check)
        hint = QLabel("PDF, EPUB, HTML or text files of books you own. They're kept "
                      "only on this computer.")
        hint.setWordWrap(True)
        hint.setForegroundRole(QPalette.PlaceholderText)
        left.addWidget(hint)
        lw = QWidget()
        lw.setLayout(left)
        lw.setFixedWidth(300)
        lay.addWidget(lw)

        right = QVBoxLayout()
        srow = QHBoxLayout()
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Search your books: words or phrases, separated by commas")
        self.search_box.returnPressed.connect(self.run_search)
        go = QPushButton("Search")
        go.clicked.connect(self.run_search)
        srow.addWidget(self.search_box, 1)
        srow.addWidget(go)
        srow.addSpacing(20)
        self.al_box = QLineEdit()
        self.al_box.setPlaceholderText("Liber AL verse, e.g. I:57")
        self.al_box.setFixedWidth(190)
        self.al_box.returnPressed.connect(self.lookup_verse)
        al_go = QPushButton("Look up")
        al_go.clicked.connect(self.lookup_verse)
        srow.addWidget(self.al_box)
        srow.addWidget(al_go)
        right.addLayout(srow)
        self.results = self._browser()
        right.addWidget(self.results, 1)
        lay.addLayout(right, 1)
        self._fill_books()
        return w

    def _fill_books(self):
        self.book_list.clear()
        for b in self.lib.books:
            it = QListWidgetItem(("📜 " if b.kind == "liber-al" else "📖 ") + b.title)
            it.setData(Qt.UserRole, b.id)
            it.setToolTip(b.source)
            self.book_list.addItem(it)
        if not self.lib.books:
            self.results.setHtml(
                "<h3>Your library is empty</h3><p>Press <b>Import…</b> and choose your "
                "copies of Crowley's books, for example <i>The Book of Thoth</i>, <i>The "
                "Vision and the Voice</i>, <i>The Holy Books of Thelema</i>, <i>Liber AL vel "
                "Legis</i> and his commentaries on it.</p><p>Every card then shows the "
                "passages that discuss it, and you can look up any verse of Liber AL with "
                "the commentaries that cite it.</p>")

    def _sel_book(self):
        it = self.book_list.currentItem()
        return it.data(Qt.UserRole) if it else None

    def _book_selected(self, it, _prev=None):
        b = self.lib.book(it.data(Qt.UserRole)) if it else None
        self.al_check.blockSignals(True)
        self.al_check.setChecked(bool(b and b.kind == "liber-al"))
        self.al_check.setEnabled(b is not None)
        self.al_check.blockSignals(False)

    def import_books(self):
        files, _ = QFileDialog.getOpenFileNames(
            self, "Import books", str(Path.home()),
            "Books (*.pdf *.epub *.txt *.md *.html *.htm);;All files (*)")
        bad = []
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            for f in files:
                try:
                    self.lib.add(f)
                except Exception as e:  # noqa: BLE001
                    bad.append(f"{Path(f).name}: {e}")
        finally:
            QApplication.restoreOverrideCursor()
        self._fill_books()
        if bad:
            QMessageBox.warning(self, "Some books weren't imported", "\n".join(bad))
        elif files:
            n = len(files)
            al = any(b.kind == "liber-al" for b in self.lib.books)
            self.statusBar().showMessage(
                f"Imported {n} book{'s' if n > 1 else ''}"
                + (" · Liber AL found" if al else ""), 5000)

    def rename_book(self):
        bid = self._sel_book()
        b = self.lib.book(bid) if bid else None
        if b:
            t, ok = QInputDialog.getText(self, "Rename", "Title:", text=b.title)
            if ok and t.strip():
                self.lib.rename(bid, t.strip())
                self._fill_books()

    def remove_book(self):
        bid = self._sel_book()
        b = self.lib.book(bid) if bid else None
        if b and QMessageBox.question(self, "Remove", f"Remove “{b.title}” from the library? "
                                      "Your original file isn't touched.") == QMessageBox.Yes:
            self.lib.remove(bid)
            self._fill_books()

    def _set_al(self, on):
        bid = self._sel_book()
        if bid:
            self.lib.set_liber_al(bid, on)
            self._fill_books()

    def run_search(self):
        terms = [t.strip() for t in self.search_box.text().split(",") if t.strip()]
        if not terms:
            return
        if not self.lib.books:
            self._fill_books()
            return
        hits = self.lib.search(terms, limit=60)
        e = html.escape
        out = [f"<h3>{len(hits)} passage{'s' if len(hits) != 1 else ''} for "
               f"{e(', '.join(terms))}</h3>"]
        for _, ps in hits:
            b = self.lib.book(ps.book)
            where = e(b.title) + (f", p. {ps.page}" if ps.page else "")
            out.append(f"<p><a href='passage:{ps.book}:{ps.index}'><b>{where}</b></a><br>"
                       f"{e(lib.snippet(ps.text, terms, 420))}</p>")
        self.results.setHtml("".join(out))

    def lookup_verse(self):
        ref = lib.parse_ref(self.al_box.text())
        e = html.escape
        if not ref:
            self.results.setHtml("<p>Type a verse like <b>I:57</b>, <b>II.9</b> or "
                                 "<b>3:1</b>.</p>")
            return
        ch, v = ref
        out = [f"<h2>Liber AL vel Legis {lib.ROMAN[ch]}:{v}</h2>"]
        verse = self.lib.verse(ch, v)
        if verse:
            out.append(f"<blockquote style='font-size:115%'>{e(verse)}</blockquote>")
        elif not self.lib.liber_al():
            out.append("<p style='color:#8a8496'>Import your copy of Liber AL (or tick "
                       "<i>This is Liber AL vel Legis</i> for it) to see the verse here.</p>")
        else:
            out.append("<p style='color:#8a8496'>That verse wasn't found in your copy.</p>")
        com = self.lib.commentary(ch, v)
        out.append(f"<h3>Passages that cite it ({len(com)})</h3>")
        if not com:
            out.append("<p style='color:#8a8496'>None found in your other books.</p>")
        for ps in com:
            b = self.lib.book(ps.book)
            where = e(b.title) + (f", p. {ps.page}" if ps.page else "")
            out.append(f"<p><a href='passage:{ps.book}:{ps.index}'><b>{where}</b></a><br>"
                       f"{e(ps.text[:700])}{'…' if len(ps.text) > 700 else ''}</p>")
        self.results.setHtml("".join(out))

    # ----------------------------------------------------------- journal
    def _journal_tab(self) -> QWidget:
        w = QWidget()
        lay = QHBoxLayout(w)
        left = QVBoxLayout()
        self.j_list = QListWidget()
        self.j_list.currentItemChanged.connect(self._journal_selected)
        left.addWidget(self.j_list, 1)
        row = QHBoxLayout()
        exp = QPushButton("Export…")
        exp.clicked.connect(self.export_journal)
        dele = QPushButton("Delete")
        dele.clicked.connect(self.delete_reading)
        row.addWidget(exp)
        row.addWidget(dele)
        left.addLayout(row)
        lw = QWidget()
        lw.setLayout(left)
        lw.setFixedWidth(320)
        lay.addWidget(lw)
        right = QVBoxLayout()
        self.j_view = self._browser()
        right.addWidget(self.j_view, 2)
        right.addWidget(QLabel("Notes"))
        self.j_notes = QPlainTextEdit()
        self.j_notes.textChanged.connect(self._notes_changed)
        right.addWidget(self.j_notes, 1)
        lay.addLayout(right, 1)
        self._fill_journal()
        return w

    def _fill_journal(self):
        self.j_list.clear()
        for r in self.journal.readings:
            q = r.question or BY_KEY.get(r.spread, SPREADS[0]).name
            it = QListWidgetItem(f"{r.time.replace('T', ' ')}\n{q}")
            it.setData(Qt.UserRole, r.id)
            self.j_list.addItem(it)
        if not self.journal.readings:
            self.j_view.setHtml("<p style='color:#8a8496'>Readings you save appear here.</p>")

    def _sel_reading(self) -> Reading | None:
        it = self.j_list.currentItem()
        rid = it.data(Qt.UserRole) if it else None
        return next((r for r in self.journal.readings if r.id == rid), None)

    def _journal_selected(self, *_):
        r = self._sel_reading()
        if not r:
            return
        s = BY_KEY.get(r.spread, SPREADS[0])
        e = html.escape
        out = [f"<h2>{e(r.question or s.name)}</h2>",
               f"<p style='color:#8a8496'>{e(r.time.replace('T', ' '))} · {e(r.thelemic)} · "
               f"{e(s.name)}</p>"]
        for i, cid in enumerate(r.cards):
            c = BY_ID.get(cid)
            if not c:
                continue
            label = s.positions[i][0] if i < len(s.positions) else f"Card {i + 1}"
            out.append(f"<p><b>{e(label)}:</b> {e(c.name)}"
                       + (f" — <span style='color:{GOLD}'>{e(c.title)}</span>"
                          if c.arcana == "minor" else "")
                       + f"<br><span style='color:#b9b2c6'>{e(c.meaning)}</span></p>")
        self.j_view.setHtml("".join(out))
        self.j_notes.blockSignals(True)
        self.j_notes.setPlainText(r.notes)
        self.j_notes.blockSignals(False)

    def _notes_changed(self):
        r = self._sel_reading()
        if r:
            r.notes = self.j_notes.toPlainText()
            self.journal.save()

    def delete_reading(self):
        r = self._sel_reading()
        if r and QMessageBox.question(self, "Delete", "Delete this reading?") == QMessageBox.Yes:
            self.journal.delete(r.id)
            self._fill_journal()

    def export_journal(self):
        if not self.journal.readings:
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export journal",
                                              str(Path.home() / "tarot-journal.md"),
                                              "Markdown (*.md)")
        if not path:
            return
        lines = ["# Tarot journal", ""]
        for r in self.journal.readings:
            s = BY_KEY.get(r.spread, SPREADS[0])
            lines += [f"## {r.time.replace('T', ' ')} — {r.question or s.name}", "",
                      f"*{r.thelemic}* · {s.name}", ""]
            for i, cid in enumerate(r.cards):
                c = BY_ID.get(cid)
                label = s.positions[i][0] if i < len(s.positions) else f"Card {i + 1}"
                if c:
                    lines.append(f"- **{label}:** {c.name}"
                                 + (f" ({c.title})" if c.arcana == "minor" else ""))
            if r.notes.strip():
                lines += ["", r.notes.strip()]
            lines.append("")
        Path(path).write_text("\n".join(lines), encoding="utf-8")
        self.statusBar().showMessage(f"Exported to {Path(path).name}", 4000)


def main(argv=None) -> int:
    argv = list(sys.argv if argv is None else argv)
    app = QApplication(argv)
    app.setApplicationName(APP_NAME)
    app.setDesktopFileName(APP_ID)
    app.setWindowIcon(app_icon())
    apply_dark(app)
    win = MainWindow()
    win.show()
    return app.exec()
