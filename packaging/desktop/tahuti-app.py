"""Starts Tahuti in the packaged macOS and Windows apps."""
import sys


def selftest() -> int:
    """`Tahuti --selftest [log file]`: check that everything the app needs is in the
    package (the build runs this; it needs no screen). A Windows app has no console,
    so what it finds can go in a file."""
    import faulthandler
    import os
    import tempfile
    from datetime import datetime
    from pathlib import Path
    log = open(sys.argv[2], "w", encoding="utf-8", buffering=1) if len(sys.argv) > 2 else sys.stdout
    if log:
        faulthandler.enable(log)

    def say(text):
        if log:
            print(text, file=log, flush=True)
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ["XDG_DATA_HOME"] = tempfile.mkdtemp()     # leave the real library alone
    from PySide6.QtCore import qInstallMessageHandler
    from PySide6.QtGui import QPainter, QPixmap
    from PySide6.QtWidgets import QApplication
    from tahuti import __version__, calculator, gui, library
    from tahuti.cards import DECK
    from tahuti.faces import draw_card
    from tahuti.support import IMAGE
    qInstallMessageHandler(lambda _kind, _where, text: say(f"Qt: {text}"))
    app = QApplication([])
    icon = gui.app_icon().pixmap(64, 64)
    # a PDF with one line of text, to check that importing PDFs works
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
    w = PdfWriter()
    page = w.add_blank_page(300, 300)
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                             NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    page[NameObject("/Resources")] = DictionaryObject(
        {NameObject("/Font"): DictionaryObject({NameObject("/F1"): w._add_object(font)})})
    body = DecodedStreamObject()
    line = "The Lord of Strife is Saturn in Leo, and this line is long enough to import."
    body.set_data(f"BT /F1 12 Tf 10 100 Td ({line}) Tj ET".encode())
    page[NameObject("/Contents")] = w._add_object(body)
    pdf = Path(os.environ["XDG_DATA_HOME"]) / "test.pdf"
    with open(pdf, "wb") as f:
        w.write(f)
    books = library.Library()
    books.add(pdf)
    win = gui.MainWindow()
    win.show()
    app.processEvents()
    pm = QPixmap(200, 320)
    p = QPainter(pm)
    for c in DECK:
        draw_card(p, pm.rect().toRectF(), c)
    p.end()
    zone = calculator.local_zone_name()
    say(f"time zone: {zone}")
    checks = {"icon": not icon.isNull() and icon.toImage().pixelColor(32, 58).alpha() > 0,
              "support image": IMAGE.is_file(),
              "PDF import": bool(books.search(["Strife"])),
              "time zones": "Dies Saturni" in calculator.date_in_zone(
                  datetime(2026, 12, 19, 9, 30), "Asia/Tokyo")[0]}
    win.close()
    app.aboutToQuit.emit()           # waits for the check for Ollama
    bad = [k for k, ok in checks.items() if not ok]
    say(f"Tahuti {__version__}: " + (f"FAILED: {', '.join(bad)}" if bad else "all good"))
    return 1 if bad else 0


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    from tahuti.gui import main
    sys.exit(main())
