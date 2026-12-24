"""What each system does its own way."""
import sys
import time

from tahuti import calculator, library, paths
from tahuti.journal import Journal, Reading


def test_files_go_where_each_system_keeps_them(monkeypatch, tmp_path):
    monkeypatch.delenv("XDG_DATA_HOME", raising=False)
    monkeypatch.setattr(paths.Path, "home", classmethod(lambda c: tmp_path))
    monkeypatch.setenv("APPDATA", str(tmp_path / "Roaming"))
    for system, where in {"linux": ".local/share", "win32": "Roaming",
                          "darwin": "Library/Application Support"}.items():
        monkeypatch.setattr(sys, "platform", system)
        assert paths.data_dir() == tmp_path / where / "tahuti"
        assert library.library_dir() == tmp_path / where / "tahuti" / "library"


def test_symbols_and_hebrew_survive(monkeypatch, tmp_path):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    text = "Tzaddi צ is not the Star.\n\n☉ in 12° ♐ — Séance, page one, with enough text.\fPage two"
    book = tmp_path / "book.txt"
    book.write_text(text, encoding="utf-8")
    lib = library.Library()
    b = lib.add(book, "Liber ♄")
    again = library.Library()
    assert again.books[0].title == "Liber ♄"
    assert "צ" in again.search(["Star"])[0][1].text
    assert [p.page for p in again.passages(b)][-1] == 2
    Journal().add(Reading("2026-12-24T12:00", "☽ in ♎", "?", "one", ["wands-5"], "é"))
    assert Journal().readings[0].notes == "é"


def test_this_computers_time_zone_is_known():
    from zoneinfo import ZoneInfo
    ZoneInfo(calculator.local_zone_name())
    assert "Asia/Tokyo" in calculator.available_timezones()


def test_quitting_waits_for_the_check_for_ollama(monkeypatch, tmp_path):
    monkeypatch.setenv("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
    from PySide6.QtWidgets import QApplication
    from tahuti import gui, oracle
    app = QApplication.instance() or QApplication([])

    def slow(_self):
        time.sleep(0.5)
        return {"available": False, "models": [], "model": ""}

    monkeypatch.setattr(oracle.Ollama, "status", slow)
    win = gui.MainWindow()
    assert win._probe.isRunning()
    app.aboutToQuit.emit()
    assert not win._probe.isRunning()
    win.close()
